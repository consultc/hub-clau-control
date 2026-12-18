"""Consulta de processos SEI-RJ na nuvem (GitHub Actions) para o Clau Control Process.

Roda no GitHub, com o PC desligado. Lê a consulta pública de cada processo pelo link direto
(sem captcha, sem login), compara com a última leitura e grava em nuvem.json (sem cifra).

Agenda: cada monitor é "diario" (todo dia, 9h e 16h) ou "semanal" (segunda, 9h). A frequência vem de
agenda.json na raiz (ou da variável SEI_AGENDA, se definida, com o mesmo formato) e, se o processo não
estiver lá, do campo "frequencia" do monitor. Sem nenhum dos dois, o monitor é semanal.

Comandos (rodar na raiz do repositório):
  python nuvem/sei_nuvem.py rodar [diario|semanal|--todos]
                                                  consulta os monitores da rodada (ou todos)
  python nuvem/sei_nuvem.py remover <id> <quem>   marca um monitoramento como removido
  python nuvem/sei_nuvem.py adicionar <arq.json>  inclui monitor(es) a partir de um JSON (uso local)
  python nuvem/sei_nuvem.py ativo <id>            imprime ATIVO ou REMOVIDO
  python nuvem/sei_nuvem.py abrir-dados           tira a cifra de dados.json e nuvem.json (precisa de HUB_SENHA)
"""
import base64, datetime as dt, html, json, os, re, sys, urllib.parse, urllib.request
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.path.join(RAIZ, "dados.json")
NUVEM = os.path.join(RAIZ, "nuvem.json")
AGENDA = os.path.join(RAIZ, "agenda.json")
BRT = dt.timezone(dt.timedelta(hours=-3))
agora = lambda: dt.datetime.now(BRT)
b64 = lambda b: base64.b64encode(b).decode()


# ---------- arquivos ----------
# Desde 14/12/2026 os dados ficam SEM cifra (decisão do usuário). Arquivos ainda cifrados (o dados.json que a
# rotina do computador publica, ou versões antigas) são abertos com a senha HUB_SENHA e regravados em texto aberto.
def ler(caminho):
    p = json.load(open(caminho, encoding="utf-8"))
    if "data" not in p or "iv" not in p:
        return p, False
    senha = os.environ.get("HUB_SENHA")
    if not senha:
        raise SystemExit(f"{os.path.basename(caminho)} está cifrado e falta a senha (variável HUB_SENHA).")
    k = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=base64.b64decode(p["salt"]),
                   iterations=p["iterations"]).derive(senha.encode())
    return json.loads(AESGCM(k).decrypt(base64.b64decode(p["iv"]), base64.b64decode(p["data"]), None)), True


def gravar(caminho, dados):
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
        f.write("\n")


def abrir():
    if not os.path.exists(NUVEM):
        return {"monitores": [], "estado": {}, "historico": {}, "removidos": []}
    return ler(NUVEM)[0]


def fechar(dados):
    dados["atualizadoEm"] = agora().strftime("%d/%m/%Y, %H:%M:%S")
    gravar(NUVEM, dados)


def abrir_arquivos():
    """Tira a cifra de dados.json e nuvem.json, se ainda estiverem cifrados."""
    for caminho in (DADOS, NUVEM):
        if os.path.exists(caminho):
            dados, estava = ler(caminho)
            if estava:
                gravar(caminho, dados)
            print(os.path.basename(caminho), "aberto agora" if estava else "já estava aberto")


# ---------- leitura do SEI ----------
def limpa(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def linhas_tabela(pagina, tid):
    m = re.search(r'<table[^>]*id="%s".*?</table>' % tid, pagina, flags=re.S)
    if not m:
        return []
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(0), flags=re.S):
        cels = [limpa(td) for td in re.split(r"<td[^>]*>", tr)[1:]]  # o SEI deixa <td> sem fechar
        if cels and any(cels):
            out.append(cels)
    return out


def consultar(link):
    # O SEI-RJ não responde a servidores fora do Brasil: na nuvem, a página vem pela ponte em São Paulo
    # (Google Cloud, função sei-ponte). No PC, SEI_PONTE fica vazio e o link é aberto direto.
    ponte = os.environ.get("SEI_PONTE", "").strip()
    url = f"{ponte}?u={urllib.parse.quote(link, safe='')}" if ponte else link
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Clau Control Process; consulta SEI)"})
    with urllib.request.urlopen(req, timeout=90) as r:
        pagina = r.read().decode("iso-8859-1", errors="replace")
    cab = {c[0].rstrip(":"): c[1] for c in linhas_tabela(pagina, "tblCabecalho") if len(c) >= 2 and c[0].endswith(":")}
    if not cab.get("Processo"):
        raise RuntimeError("a página do SEI não trouxe o processo (link expirou ou o site mudou)")
    docs = []
    for c in linhas_tabela(pagina, "tblDocumentos"):
        c = [x for x in c if x]
        if len(c) >= 5 and re.match(r"\d{2}/\d{2}/\d{4}$", c[-3]):
            docs.append({"numero": c[-5], "tipo": c[-4], "data": c[-3], "inclusao": c[-2], "unidade": c[-1]})
    ands = [{"dataHora": c[0], "unidade": c[1], "descricao": c[2]} for c in linhas_tabela(pagina, "tblHistorico")
            if len(c) >= 3 and re.match(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}", c[0])]
    ands.sort(key=lambda a: dt.datetime.strptime(a["dataHora"], "%d/%m/%Y %H:%M"), reverse=True)
    unidades = {limpa(s): limpa(n) for n, s in
                re.findall(r'<a[^>]*title="([^"]+)"[^>]*class="ancoraSigla"[^>]*>([^<]+)</a>', pagina)}
    return {"consultadoEm": agora().strftime("%d/%m/%Y, %H:%M:%S"), "processo": cab.get("Processo"),
            "tipo": cab.get("Tipo"), "dataGeracao": cab.get("Data de Geração"), "interessados": cab.get("Interessados"),
            "acessoRestrito": "Acesso Restrito" in pagina, "unidadeAtual": ands[0]["unidade"] if ands else "",
            "unidades": unidades, "documentos": docs, "andamentos": ands}


ALERTA = re.compile(r"intima|notifica|decis|julg|ciência|ciencia|exig|acórdão|acordao|recurso|prazo|auto de infra", re.I)


def resumo(novo, velho):
    """(texto, importante?, novidade?)"""
    hoje = agora().strftime("%d/%m/%Y")
    if not velho:
        return (f"primeira leitura: {len(novo['documentos'])} documentos, {len(novo['andamentos'])} andamentos, "
                f"está em {novo['unidadeAtual']}", False, False)
    kd = {(d["numero"], d["tipo"]) for d in velho.get("documentos", [])}
    ka = {(a["dataHora"], a["unidade"], a["descricao"]) for a in velho.get("andamentos", [])}
    dn = [d for d in novo["documentos"] if (d["numero"], d["tipo"]) not in kd]
    an = [a for a in novo["andamentos"] if (a["dataHora"], a["unidade"], a["descricao"]) not in ka]
    if not dn and not an:
        return f"sem novidades ({hoje}); segue em {novo['unidadeAtual']}", False, False
    partes, imp = [], False
    da = [d for d in dn if ALERTA.search(d["tipo"])]
    aa = [a for a in an if ALERTA.search(a["descricao"])]
    if da:
        partes.append("DOCUMENTO IMPORTANTE: " + "; ".join(f"{d['tipo']} ({d['data']})" for d in da))
    if aa:
        partes.append("ATENÇÃO: " + "; ".join(f"{a['descricao'][:120]} ({a['dataHora']})" for a in aa[:3]))
    imp = bool(da or aa)
    outros = [d for d in dn if d not in da]
    if outros:
        partes.append(f"{len(outros)} documento(s) novo(s): " + "; ".join(f"{d['tipo']} ({d['data']})" for d in outros[:4]))
    if an:
        partes.append(f"andou: {an[0]['descricao']} em {an[0]['unidade']} ({an[0]['dataHora']})")
    if velho.get("unidadeAtual") != novo["unidadeAtual"]:
        partes.append(f"mudou de {velho.get('unidadeAtual')} para {novo['unidadeAtual']}")
    return " | ".join(partes), imp, True


# ---------- comandos ----------
def saida(nome, valor):
    arq = os.environ.get("GITHUB_OUTPUT")
    if arq:
        with open(arq, "a", encoding="utf-8") as f:
            f.write(f"{nome}={valor}\n")
    print(f"{nome}: {valor}")


TEXTO_AGENDA = {"diario": "Todo dia às 9h e às 16h", "semanal": "Toda segunda às 9h"}
so_num = lambda s: re.sub(r"\D", "", str(s or ""))


def aplicar_agenda(d):
    """Grava em cada monitor a frequência vinda de SEI_AGENDA. Devolve os processos da agenda sem monitor."""
    try:
        bruto = os.environ.get("SEI_AGENDA") or (open(AGENDA, encoding="utf-8").read() if os.path.exists(AGENDA) else "{}")
        agenda = {so_num(k): v for k, v in json.loads(bruto).items() if not k.startswith("_")}
    except ValueError:
        print("agenda.json/SEI_AGENDA não é um JSON válido; agenda ignorada")
        agenda = {}
    vistos = set()
    for m in d["monitores"]:
        f = agenda.get(so_num(m.get("processo"))) or m.get("frequencia") or "semanal"
        m["frequencia"] = f if f in TEXTO_AGENDA else "semanal"
        m["agenda"] = TEXTO_AGENDA[m["frequencia"]]
        if m.get("ativo", True):
            vistos.add(so_num(m.get("processo")))
    return [k for k in agenda if k not in vistos]


def rodar(rodada):
    d = abrir()
    faltando = aplicar_agenda(d)
    hoje = agora().strftime("%d/%m/%Y")
    if not any(m.get("ativo", True) and rodada in ("todos", m["frequencia"]) for m in d["monitores"]):
        print("nenhum processo nesta rodada; nada foi consultado nem gravado")
        return
    novidade = importante = falha = False
    for m in d["monitores"]:
        if not m.get("ativo", True) or (rodada != "todos" and m["frequencia"] != rodada):
            continue
        try:
            novo = consultar(m["link"])
            texto, imp, nov = resumo(novo, d["estado"].get(m["id"]))
            d["estado"][m["id"]] = novo
            novidade |= nov
            importante |= imp
        except Exception as e:  # registra e segue com os outros
            texto, falha = f"FALHA na consulta: {e}", True
        d["historico"].setdefault(m["id"], []).append({"data": hoje, "resultado": texto})
        # o log do Actions é público: não imprime número nem conteúdo do processo
        print(f"monitor {str(m.get('id'))[:6]}…:", "falha" if texto.startswith("FALHA") else "ok")
    for n in faltando:
        print("um processo da agenda está sem monitor (falta o link direto do SEI), terminado em", n[-7:-4])
    fechar(d)
    if importante:
        saida("aviso", f"Clau Control: ATENÇÃO, novidade importante em processo SEI ({hoje})")
    elif falha:
        saida("aviso", f"Clau Control: uma consulta SEI falhou ({hoje})")
    elif novidade:
        saida("aviso", f"Clau Control: processo SEI andou ({hoje})")
    elif faltando and rodada in ("semanal", "todos"):
        saida("aviso", f"Clau Control: {len(faltando)} processo(s) da agenda SEI sem link para consultar ({hoje})")


def remover(mid, quem):
    d = abrir()
    achou = False
    for m in d["monitores"]:
        if m["id"] == mid and m.get("ativo", True):
            m["ativo"], m["removidoEm"], achou = False, agora().strftime("%d/%m/%Y %H:%M"), True
    if not any(r["id"] == mid for r in d["removidos"]):
        d["removidos"].append({"id": mid, "quando": agora().strftime("%d/%m/%Y %H:%M"), "por": quem})
    fechar(d)
    saida("resultado", "removido da consulta na nuvem" if achou else "marcado como removido (rotina local)")


def adicionar(arq):
    d = abrir()
    novos = json.load(open(arq, encoding="utf-8"))
    for n in (novos if isinstance(novos, list) else [novos]):
        est, hist = n.pop("estado", None), n.pop("historico", None)
        n.setdefault("ativo", True)
        n.setdefault("criadoEm", agora().strftime("%d/%m/%Y"))
        d["monitores"] = [m for m in d["monitores"] if m["id"] != n["id"]] + [n]
        d["removidos"] = [r for r in d["removidos"] if r["id"] != n["id"]]
        if est:
            d["estado"][n["id"]] = est
        if hist:
            d["historico"][n["id"]] = hist
        print("incluído:", n["id"], n.get("processo"))
    fechar(d)


def ativo(mid):
    d = abrir()
    print("REMOVIDO" if any(r["id"] == mid for r in d["removidos"]) else "ATIVO")


if __name__ == "__main__":
    a = sys.argv[1:] or ["rodar"]
    if a[0] == "rodar":
        rodada = "todos" if "--todos" in a else next((x for x in a[1:] if x in TEXTO_AGENDA), "todos")
        rodar(rodada)
    elif a[0] == "remover":
        remover(a[1].strip(), a[2] if len(a) > 2 else "?")
    elif a[0] == "adicionar":
        adicionar(a[1])
    elif a[0] == "abrir-dados":
        abrir_arquivos()
    elif a[0] == "ativo":
        ativo(a[1])
    else:
        raise SystemExit(__doc__)

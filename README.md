# Clau Control Process

Painel de monitoramento de processos da Receita Federal (e-CAC / e-Processo) e do SEI-RJ.
Site: GitHub Pages deste repositório.

- `dados.json`: processos da Receita, gravados pela rotina do app Claude no computador (e-CAC com certificado). Se chegar cifrado, o Actions tira a cifra com o segredo HUB_SENHA.
- `nuvem.json`: processos do SEI-RJ, gravados pelo GitHub Actions (`.github/workflows/sei-nuvem.yml` e `nuvem/sei_nuvem.py`).
- `agenda.json`: qual processo SEI é consultado todo dia (9h e 16h) e qual só às segundas (9h).
- `ponte-gcp/`: função no Google Cloud em São Paulo que busca a consulta pública do SEI-RJ (o SEI bloqueia acessos de fora do Brasil).

Os dados ficam em texto aberto: o site e o repositório são públicos (decisão de 14/12/2026).

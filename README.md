# Clau Control Process

Painel de monitoramento de processos da Receita Federal (e-CAC / e-Processo) e do SEI-RJ.
Site: GitHub Pages deste repositório.

- `dados.json`: processos da Receita, gravados pela rotina do app Claude no computador (e-CAC com certificado). Se chegar cifrado, o Actions tira a cifra com o segredo HUB_SENHA.
- `nuvem.json`: processos do SEI-RJ, gravados pelo GitHub Actions (`.github/workflows/sei-nuvem.yml` e `nuvem/sei_nuvem.py`).
- `agenda.json`: qual processo SEI é consultado todo dia (9h e 16h) e qual só às segundas (9h).
- `fluxos.json`: processos de trabalho do setor de Estratégia (áreas + lista), feitos pela habilidade Blackbelt do app Claude. A página monta sozinha o Mapa de processos, o desenho de cada fluxo e a página Automações (o que o Claude faz em cada atividade, % de automação e nível de interferência humana).
- Cada processo tem o botão "Imprimir ou salvar em PDF" (folha deitada; as setas acompanham cada passo na quebra de página). Quando há casos medidos pelo Blackbelt, o processo mostra "Medido até agora".
- `dados.json` também leva a data de vencimento do certificado usado na consulta da Receita e avisos com data marcada: o Início avisa 45 dias antes do vencimento.
- Na página da Receita a empresa aparece só com um apelido ("Empresa 1"). Nome, CNPJ e procurador ficam no computador do escritório e não entram no `dados.json`.
- O robô do SEI roda só às segundas, 9h. A rodada diária está desligada (linhas comentadas em `.github/workflows/sei-nuvem.yml`).
- `ponte-gcp/`: função no Google Cloud em São Paulo que busca a consulta pública do SEI-RJ (o SEI bloqueia acessos de fora do Brasil).

Os dados ficam em texto aberto: o site e o repositório são públicos (decisão de 14/12/2026).

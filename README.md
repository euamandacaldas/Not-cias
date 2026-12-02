# RADAR — portal pessoal de notícias

Edição diária às **08h (Brasília)**, 10 categorias, 3 camadas por notícia (Informe-se, Entenda, Explique) + referências e checagem. Custo extra: **R$0** (GitHub Free + Cloudflare Free + franquia do Claude Pro). Veja o passo a passo completo em [`docs/TUTORIAL.md`](docs/TUTORIAL.md).

## Como funciona
1. **GitHub Actions** coleta feeds a cada 3h (`collect.yml`) e descobre/valida fontes (`discover-sources.yml`, semanal).
2. **Tarefas agendadas do Claude** (18h, 23h, 04h) processam a fila usando `prompts/batch.md` e gravam em branches `claude/*`.
3. `integrate-claude-branches.yml` (roda do `main`, trata os branches como dados, nunca executa código deles) confere caminhos permitidos, imutabilidade, testes e validação; só então integra. `fetch-evidence.yml` lê diretamente as fontes oficiais de itens em legislação/saúde/ciência.
4. `close-edition.yml` (07h BRT) monta a edição; `publish.yml` começa 07h50, espera até 08h00 e publica **sem depender do Claude** (o GitHub não garante pontualidade: há slots redundantes e o atraso é exibido). Antes das 08h nenhum conteúdo vai ao site. O modo de publicação é decidido por `scripts/deploy_guard.py`: sem proteção comprovada, só uma casca sem conteúdo.

## Instalar e rodar localmente
```
pip install -r requirements.txt
python3 scripts/run_tests.py --sem-navegador
python3 scripts/build_site.py --now 2026-12-02T11:00:00Z   # gera site/
python3 -m http.server -d site 8000                       # http://localhost:8000
```
Navegador real (opcional): `pip install playwright`, Chrome instalado, `python3 tests/browser_test.py`.

## Configurar
`config/` (fontes, pesos, limites de lote, limiares de confiabilidade) · `config/source_candidates.json` (fontes candidatas) · segredos no GitHub (nunca no código): `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `RADAR_PASSPHRASE` (plano B) · variáveis `RADAR_URL`, `RADAR_PROTECAO_TIPO` (`senha`|`access`), `RADAR_PROTECAO_VALIDADA`. Aprovação humana: `scripts/approve.py`.

## Implantar
Siga `docs/TUTORIAL.md`. A 1ª implantação é só a casca (sem conteúdo); os dados reais só saem após `RADAR_PROTECAO_TIPO` + `RADAR_PROTECAO_VALIDADA=true` e comprovação automática.

## Recuperação
Fila corrompida: `python3 scripts/restore_state.py`. Material errado: gere `vN+1` (nunca edite versões publicadas). Atraso do GitHub: há 4 slots de publicação; reexecutar é seguro.

## Estrutura
`radar/` biblioteca · `scripts/` pipeline · `schemas/` · `data/` conteúdo · `state/` fila e relatórios · `site/` portal · `tests/` · `prompts/` · `.github/workflows/`.

# Continuidade (atualizado)
**Estado:** POC evoluída. Pipeline, esquemas v2, motor de confiabilidade, fila persistente, portal editorial, teleprompter, plano B cifrado, descoberta de fontes, 5 workflows e testes prontos e executados localmente (unitário, simulação e navegador real). Nada foi executado em produção.
**Retomar:** `pip install -r requirements.txt` · `python3 scripts/run_tests.py` · `python3 scripts/build_site.py --now 2026-12-02T11:00:00Z --inline site/radar-poc.html`.
**Materiais:** `data/materials/<id>/` (3 reais, todos "apto" pelas 4 etapas; revisão humana pendente). Edição atual: `data/editions/2026-12-02/edition.v4.json`.
**Rodada de correções pré-implantação:** concluída (fila por etapas, integração segura, guarda de implantação, 08h, domínio crítico, histórico, custos). Resultados em state/test_report.json.
**Pendente (produção):** repositório privado, vínculo GitHub↔Claude, tarefas agendadas 18h/23h/04h, Cloudflare Worker (Static Assets) + proteção, segredos, variável `RADAR_PROTECAO_VALIDADA`, primeira coleta, medição de consumo, degraus de capacidade (5/10/15/20/35), verificação de rede do ambiente do Claude.
**Regras:** custo R$0; sem créditos extras; sem API paga; publicação das 08h BRT (11:00 UTC) feita pelo `publish.yml`, nunca por nova execução do Claude; correções criam vN+1.

# Tutorial único de implantação — só o que depende de você
Faça na ordem. **Nunca cole senhas, tokens ou chaves na conversa.** Itens marcados *(verificar)* mudam com o tempo: confirme na tela. Custo extra: R$0 — nada abaixo exige cartão, API paga ou créditos extras.

## A. Obrigatório

**1. Repositório privado.** https://github.com/new → nome `radar` → **Private** → sem README → Create.

**2. Enviar os arquivos.** Descompacte o ZIP. No repositório: *uploading an existing file* e arraste TUDO, inclusive a pasta oculta `.github` (Mac: Cmd+Shift+. ; Windows: "itens ocultos"). Commit em `main`.

**3. GitHub: custo zero e travas.**
- https://github.com/settings/billing → **sem forma de pagamento** (sem cartão o uso é só bloqueado ao fim da cota) e *Budgets*/limite em **US$0**. O plano Free dá ~2.000 min/mês de Actions em repositório privado *(verificar)*. O consumo estimado do RADAR está em `python3 scripts/estimate_actions_cost.py` (≈ 1.200 min/mês; confira o real em Billing → Usage).
- Repositório → Settings → Actions → General → *Workflow permissions* = **Read repository contents** (os workflows pedem só o que precisam). Desmarque *Allow GitHub Actions to create and approve pull requests*.
- **Branch protection**: Settings → Rules → Rulesets → New branch ruleset → alvo `main` → marque apenas *Restrict deletions* e *Block force pushes* (não exija PR: os workflows gravam direto no `main`).

**4. Ligar o GitHub ao Claude.** https://claude.ai/code → conecte o GitHub e autorize **somente o repositório `radar`** (*Only select repositories*). Não conceda a permissão "Workflows" ao app do Claude: assim ele não consegue alterar `.github/`.

**5. Créditos extras do Claude desligados.** https://claude.ai/settings/usage → mantenha **Extra usage** *desativado*. Se a franquia acabar, o lote para e a fila continua na etapa em que estava.

**6. Cloudflare: usar o Worker `radar` que você já criou (Workers + Static Assets, sem Pages).**
- Confirme o nome do Worker: Workers & Pages → `radar` (precisa ser exatamente `radar`, igual ao `name` de `wrangler.jsonc`). Se ele estiver ligado a um repositório (*Settings → Builds*), desconecte; quem publica é o GitHub Actions.
- **Token:** https://dash.cloudflare.com/profile/api-tokens → *Create Token* → modelo **Edit Cloudflare Workers** → em *Account Resources* escolha a sua conta → *Continue* → *Create Token* → copie (ele só aparece uma vez).
- **Account ID:** Workers & Pages → página inicial da conta, coluna da direita (*Account ID*).
- No GitHub: Settings → Secrets and variables → Actions → aba **Secrets** → *New repository secret*: `CLOUDFLARE_API_TOKEN` e `CLOUDFLARE_ACCOUNT_ID`. Aba **Variables**: `RADAR_URL` = `https://radar.acaldaspsi.workers.dev` (sem barra no fim).

**7. Implantação inicial SEM conteúdo real.** Actions → *publish* → Run workflow. Sem as variáveis de proteção, o RADAR publica só a **casca** com `wrangler deploy` (nenhum dado real; `scripts/deploy_guard.py` decide). Para testar também a senha, crie antes o segredo `RADAR_PASSPHRASE` (14+ caracteres): a casca sai cifrada e você testa o login com dados vazios.

**8. Proteger o portal (escolha UMA) e testar TODAS as URLs.**
- **Plano A — Cloudflare Access (Zero Trust Free, até 50 usuários):** Worker `radar` → *Settings* → *Domains & Routes* → na linha `workers.dev` clique em *Enable Cloudflare Access* (e também nas *Preview URLs*, se aparecerem) → *Manage Cloudflare Access* → política *Allow* só com o seu e-mail. Se o Cloudflare pedir cartão *(verificar)*, **pare** e use o plano B.
- **Plano B — senha no navegador (sem cartão):** segredo `RADAR_PASSPHRASE`. Todo o conteúdo (incluindo o histórico) sai cifrado em AES-256-GCM; a URL `workers.dev` fica pública mas só mostra o formulário de senha. Funciona igual em Workers (os arquivos cifrados são só assets estáticos).
- Teste em janela anônima, sem login: `https://radar.acaldaspsi.workers.dev/`, `/data.json`, `/data.enc.json` e `/archive/2026-12-02.json`. Plano A: todas devem pedir login. Plano B: `/data.json` e `/archive/…json` dão 404, e os `.enc.json` não têm texto legível. Preview URLs estão desativadas em `wrangler.jsonc` (`preview_urls: false`).

**9. Liberar os dados reais.** Só depois do passo 8, em Variables: `RADAR_PROTECAO_TIPO` = `access` ou `senha`, e `RADAR_PROTECAO_VALIDADA` = `true`. Mesmo assim o workflow só publica conteúdo se comprovar a proteção: com `senha`, exige o segredo (14+ caracteres); com `access`, faz uma sondagem anônima e, se qualquer URL responder aberta, publica só a casca. Depois de cada publicação ele verifica de novo e, se algo estiver exposto, reimplanta a casca.

**10. Tarefas agendadas do Claude.** https://claude.ai/code/routines → *New routine* ×3, repositório `radar`, prompt "Siga prompts/batch.md, lote XXh". Horários (America/São Paulo): **18:00**, **23:00**, **04:00**. Rede: padrão (Limited). Eles gravam só em branches `claude/*`; a integração ao `main` é feita pelo workflow *integrate-claude-branches* (22:30, 03:30, 08:30 UTC) com código do `main` — nunca executa código do branch.

**11. Primeira coleta.** Actions → *discover-sources* → Run workflow; depois *collect*. Veja `state/source_discovery.json`: só fontes "aprovada_automatica" viram operacionais.

**12. Evidência direta e aprovação humana.** Itens de legislação, saúde ou ciência só ficam "aptos" com a fonte oficial lida **diretamente** (workflow *fetch-evidence*, 00:45 BRT, grava o texto e o SHA-256). Para o 6x1 da amostra: Actions → *fetch-evidence* → Run workflow; depois o lote das 04h cita o trecho literal. A **aprovação humana** é um ato seu: crie `data/materials/<id>/aprovacao.json` com `{"roteiro":"v2","aprovado_por":"Seu nome","aprovado_em":"2026-12-02T12:00:00Z"}` (pelo GitHub, no `main`) ou rode `python3 scripts/approve.py <id> --por "Seu nome"`. Vale só para aquela versão de roteiro; branches do Claude não conseguem criar esse arquivo.

**13. Primeira edição automática.** Confira no dia seguinte, no portal → Status: horário da publicação (o RADAR tenta 08h00; o GitHub não garante pontualidade, e o atraso aparece ali), testes, fontes e etapas de cada notícia.

**14. Medir consumo.** Anote em `state/consumo.json` quanto cada lote consumiu da franquia do Claude e só então aumente `batch_limit` (5 → 10 → 15 → 20 → 35), um degrau por vez.

## B. Opcional
Tema escuro (automático); Cowork como teste alternativo de rotina; domínio próprio.

## C. Futuro
Mais fontes aprovadas; ajuste de pesos; leitura integral de PDFs oficiais no `fetch-evidence`.

## Se algo falhar
Aba Actions; `python3 scripts/restore_state.py` se a fila corromper; branch reprovado: o log de *integrate-claude-branches* diz o motivo e o branch permanece intacto. Nada é publicado em texto claro sem proteção comprovada.

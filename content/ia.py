import os, sys
sys.path.insert(0, "."); sys.path.insert(0, "scripts")
from radar import lib
import matutil
U = {"es": "https://darioamodei.com/post/we-must-pace-the-frontier-part-2",
 "yh": "https://finance.yahoo.com/technology/article/anthropic-delays-training-of-its-latest-model-for-6-weeks-as-part-of-safety-push-160751461.html",
 "tc": "https://techcrunch.com/2026/11/30/anthropic-delays-its-next-ai-model-as-amodei-calls-for-laws-to-slow-the-frontier/",
 "cn": "https://www.cnbc.com/2026/11/30/anthropic-delays-ai-model-pretraining-january.html",
 "us": "https://www.usnews.com/news/business/articles/2026-11-30/anthropic-delays-the-training-of-its-latest-ai-model-over-safety-concerns",
 "st": "https://www.seattletimes.com/business/anthropic-delays-the-training-of-its-latest-ai-model-over-safety-concerns/",
 "ko": "https://komonews.com/news/connect-to-congress/anthropic-ceo-calls-for-limits-on-ai-development-as-congress-weighs-new-regulations"}
D = "2026-12-01"
S = lambda i, t, tipo, ac, og: {"id": i, "url": U[i], "title": t, "tipo": tipo, "acesso": ac, "origem": og, "acessado_em": D}
sources = [
 S("es", "Dario Amodei, We Must Pace the Frontier, Part 2 (ensaio, novembro de 2026)", "primaria", "resumo_ferramenta", "anthropic"),
 S("yh", "Yahoo Finance, Anthropic delays training of its latest model for 6 weeks (30/11/2026)", "secundaria", "resumo_ferramenta", "yahoo"),
 S("tc", "TechCrunch, Anthropic delays its next AI model as Amodei calls for laws (30/11/2026)", "secundaria", "so_snippet", "techcrunch"),
 S("cn", "CNBC, Anthropic delays pretraining of next AI model until January (30/11/2026)", "secundaria", "so_snippet", "cnbc"),
 S("us", "AP via U.S. News, Anthropic delays the training of its latest AI model (30/11/2026)", "secundaria", "so_snippet", "ap"),
 S("st", "AP via Seattle Times, Anthropic delays the training of its latest AI model", "secundaria", "so_snippet", "ap"),
 S("ko", "KOMO News, Anthropic CEO calls for limits on AI development", "secundaria", "so_snippet", "komo"),
]
E = lambda s, sup, how: {"source_id": s, "support": sup, "how": how}
C = lambda i, claim, label, ess, ev: {"id": i, "claim": claim, "label": label, "essential": ess, "evidence": ev}
claims = [
 C("a1", "A Anthropic adiou em pelo menos seis semanas o pré-treinamento do próximo modelo, de novembro para janeiro.", "fato", True,
   [E("es", "apoia", "Seção 'Voluntary Actions', item Pacing the Frontier (leitura por resumo de ferramenta)."), E("yh", "apoia", "Yahoo Finance cita a frase do ensaio sobre o adiamento de ao menos seis semanas."), E("us", "apoia", "AP: 'at least six weeks'."), E("tc", "apoia", "TechCrunch (trecho): seis semanas.")]),
 C("a2", "A empresa diz que estenderá o atraso se não estiver satisfeita com o progresso em segurança até janeiro.", "fato", True,
   [E("es", "apoia", "Mesmo item do ensaio."), E("yh", "apoia", "Yahoo Finance: o atraso pode ser estendido se o progresso for insuficiente em janeiro.")]),
 C("a3", "O ensaio afirma que o atraso não se deveu a incidentes de segurança, mas a um padrão mais alto de segurança.", "fato", True,
   [E("es", "apoia", "Ensaio: o atraso não foi motivado por incidentes de segurança."), E("st", "apoia", "AP: decisão 'not due to a specific security incident'.")]),
 C("a4", "O objetivo declarado do atraso é melhorar a segurança que protege os pesos do modelo e a qualidade do alinhamento.", "fato", True,
   [E("es", "apoia", "Ensaio, mesmo item."), E("yh", "apoia", "Yahoo Finance: segurança dos pesos e alinhamento.")]),
 C("a5", "Amodei propõe cinco princípios para uma legislação de IA: avaliação de riscos, testes e auditorias, avaliadores internos com acesso semelhante ao de funcionários, limite de velocidade contra o autoaperfeiçoamento recursivo total e ritmo da fronteira.", "fato", True,
   [E("es", "apoia", "Seção 'Proposed Principles for AI Legislation'."), E("yh", "apoia", "Yahoo Finance lista as cinco propostas."), E("ko", "apoia", "KOMO: cinco princípios.")]),
 C("a6", "Como parte do limite de velocidade, o ensaio propõe uma espera inicial de 60 a 90 dias antes de usar um modelo de fronteira mais capaz para aprimorar modelos futuros.", "fato", True,
   [E("es", "apoia", "Princípio 4 do ensaio: 'perhaps 60 to 90 days initially' (resumo)."), E("ko", "apoia", "KOMO: espera de 60 a 90 dias.")]),
 C("a7", "A Anthropic diz que testará, por conta própria, uma espera de 14 dias depois de treinar um modelo que avance a fronteira.", "fato", False,
   [E("es", "apoia", "Seção 'Voluntary Actions', item 4.")]),
 C("a8", "A Anthropic diz estar movendo mais de 100 funcionários técnicos para trabalho em alinhamento, segurança, monitoramento e salvaguardas.", "fato", False,
   [E("es", "apoia", "Seção 'Voluntary Actions', item 5.")]),
 C("a9", "O ensaio diz que a empresa não pausou a P&D interna de menor escala, o que recuperará parte (não todo) do atraso.", "fato", False,
   [E("es", "apoia", "Nota de rodapé 8."), E("tc", "apoia", "TechCrunch cita a mesma nota de rodapé.")]),
 C("a10", "O ensaio foi divulgado na segunda-feira, 30 de novembro de 2026.", "fato", True,
   [E("yh", "apoia", "Yahoo Finance: publicado em 30/11/2026, segunda-feira."), E("us", "apoia", "AP: 'Monday'."), E("tc", "apoia", "URL do TechCrunch datada de 2026/11/30."), E("es", "contexto", "A página do ensaio mostra apenas 'novembro de 2026'.")]),
 C("a11", "A Anthropic negocia ações na Nasdaq desde 19 de novembro de 2026.", "fato", False,
   [E("yh", "apoia", "Yahoo Finance: começou a negociar em 19 de novembro."), E("cn", "apoia", "CNBC: empresa começou a negociar na Nasdaq após IPO."), E("us", "apoia", "AP, legenda de foto: IPO em 19/11/2026.")]),
 C("a12", "Críticos citados pelo TechCrunch dizem que o lobby da empresa e uma minuta de projeto vazada contam uma história diferente da do ensaio.", "opiniao", False,
   [E("tc", "apoia", "Trecho de abertura da reportagem do TechCrunch.")]),
 C("a13", "No ensaio, a OpenAI é citada por ações próprias (avaliações internas de risco e uma medida de capacidade baseada em perplexidade), e não por uma proposta de política.", "fato", False,
   [E("es", "apoia", "Nota 6 e seção 'Voluntary Actions', conforme resumo de ferramenta.")]),
 C("a14", "O ensaio diz que a empresa constrói clusters de computação restritos, substitui dependências de terceiros e corrige milhares de problemas internos de segurança.", "fato", False,
   [E("es", "apoia", "Seção 'Voluntary Actions', item 5 (resumo)."), E("yh", "apoia", "Yahoo Finance: clusters restritos e substituição de software de terceiros.")]),
]
informe = {"title": "Anthropic adia o treinamento do próximo modelo e Amodei propõe regras para a IA", "category": "ia",
 "conflict_notice": "Este material foi escrito por um modelo de IA da Anthropic, empresa citada na notícia, e a Anthropic tem ações negociadas em bolsa desde 19/11/2026. Confira o ensaio original antes de repetir qualquer afirmação.",
 "summary": "Em ensaio publicado em 30 de novembro de 2026, o CEO da Anthropic, Dario Amodei, disse que a empresa adiou em pelo menos seis semanas o pré-treinamento do próximo modelo, de novembro para janeiro, para reforçar a segurança dos pesos e a qualidade do alinhamento. O texto também propõe cinco princípios para uma lei de IA.",
 "facts": [
  "Segundo o ensaio de Amodei, o pré-treinamento do próximo modelo foi adiado em pelo menos seis semanas, de novembro para janeiro.",
  "O atraso será estendido se a empresa não estiver satisfeita com o progresso em segurança até janeiro; segundo o ensaio, não houve incidente de segurança.",
  "O objetivo declarado é melhorar a segurança dos pesos do modelo e a qualidade do alinhamento.",
  "A empresa diz mover mais de 100 funcionários técnicos para segurança e alinhamento e testar uma espera de 14 dias antes de usar um novo modelo em pesquisa.",
  "Cinco princípios legislativos: avaliação de riscos, testes e auditorias, avaliadores internos, limite de velocidade contra autoaperfeiçoamento recursivo e ritmo da fronteira; a espera proposta é de 60 a 90 dias.",
  "Críticos citados pelo TechCrunch dizem que o lobby da empresa e uma minuta vazada contradizem o discurso."],
 "context": "Pré-treinamento é a fase em que um modelo de IA aprende com enormes volumes de texto. Alinhamento é o trabalho de fazer o modelo se comportar conforme a intenção humana. Pesos são os números resultantes do treinamento.",
 "relevance": "É um dos principais laboratórios de IA propondo, publicamente, regras e uma pausa voluntária. Isso influencia o debate regulatório e a concorrência.",
 "impacts": ["Não há informação, nas fontes lidas, sobre mudanças nos modelos já disponíveis.", "O debate sobre regras de ritmo para a IA ganha novo fôlego entre governos e concorrentes.", "A decisão de janeiro mostrará se o atraso será prorrogado."],
 "published_date": "2026-11-30", "event_date": "2026-11-30", "upcoming_event": "2027-01-01",
 "sources": [{"title": s["title"], "url": s["url"], "reading": s["acesso"]} for s in sources],
 "verification": {"status": "nao_verificada", "note": "Ensaio original lido por ferramenta que devolve resumo; demais fontes parciais."}}
r = matutil.save("16cdbdbe845ab6eb", informe, sources, claims, open("content/ia_entenda.md", encoding="utf-8").read(), open("content/ia_roteiro.md", encoding="utf-8").read(), 2, lib.now_utc(), motivo="correção factual com fonte primária")
print(r["gravacao"], r["factual"]["ok"], r["fontes"]["erros"], r["editorial"]["erros"], r["estrutural"]["erros"], r["status_item"])

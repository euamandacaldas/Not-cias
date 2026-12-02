import os, sys
sys.path.insert(0, "."); sys.path.insert(0, "scripts")
from radar import lib
import matutil
U_EC = "https://planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc141.htm"
U_PN = "https://www.gov.br/planalto/pt-br/acompanhe-o-planalto/noticias/2026/10/congresso-promulga-emenda-a-constituicao-que-aprova-o-fim-da-escala-6x1"
U_LEX = "https://www.lex.com.br/emenda-constitucional-no-141-de-16-de-outubro-de-2026/"
U_IRIB = "https://www.irib.org.br/?p=163857"
U_SEN = "https://www12.senado.leg.br/noticias/materias/2026/11/13/senado-aprova-fim-da-6x1-e-garante-dois-dias-de-descanso-semanal"
U_AB = "https://agenciabrasil.ebc.com.br/politica/noticia/2026-10/saiba-quando-comeca-valer-o-fim-da-escala-6-por-1"
U_CR = "https://www.canalrural.com.br/diversos/decreto-regulamenta-fim-da-escala-6x1-e-inclui-empregados-rurais/"
U_MM = "https://midiamax.com.br/brasil/2026/dou-extra-traz-decreto-regulamentacao-fim-6x1-calculo-hora-trabalho/"
U_PL = "https://pleno.news/brasil/politica-nacional/lula-assina-decreto-com-regras-do-fim-da-escala-6x1-veja-mudancas.html"
U_ME = "https://mercadoeconsumo.com.br/19/11/2026/economia/dou-extra-traz-decreto-de-regulamentacao-do-fim-da-6x1-com-calculo-da-hora-de-trabalho/"
U_JOTA = "https://www.jota.info/trabalho/senado-aprova-pec-que-impoe-fim-da-escala-6x1-texto-vai-a-promulgacao"
U_ATA = "https://www.bcb.gov.br/content/copom/atascopom/Copom282-not20261104282.pdf"
U_LEG = "https://legis.senado.leg.br/norma/44184944/publicacao/44189027"
D = "2026-12-01"
S = lambda i, u, t, tipo, ac, og: {"id": i, "url": u, "title": t, "tipo": tipo, "acesso": ac, "origem": og, "acessado_em": D}
sources = [
 S("ec", U_EC, "Planalto, Emenda Constitucional nº 141, de 16/10/2026 (texto)", "primaria", "resumo_ferramenta", "planalto"),
 S("leg", U_LEG, "Senado, Legislação: Emenda Constitucional nº 141 (publicação)", "primaria", "so_snippet", "senado-legis"),
 S("pn", U_PN, "Planalto, Congresso promulga emenda que aprova o fim da escala 6x1", "primaria", "so_snippet", "planalto-noticia"),
 S("lex", U_LEX, "Lex, EC 141 (reprodução do DOU 16/10/2026, Edição Extra-A)", "secundaria", "so_snippet", "lex"),
 S("irib", U_IRIB, "IRIB, Emenda Constitucional n. 141 (D.O.U. 16/10/2026, Edição 196-A)", "secundaria", "so_snippet", "irib"),
 S("sen", U_SEN, "Agência Senado, Senado aprova fim da 6x1 (13/11/2026)", "secundaria", "parcial", "agencia-senado"),
 S("ab", U_AB, "Agência Brasil, Saiba quando começa a valer o fim da escala 6x1", "secundaria", "parcial", "agencia-brasil"),
 S("cr", U_CR, "Canal Rural, Decreto regulamenta fim da escala 6x1", "secundaria", "resumo_ferramenta", "canalrural"),
 S("mm", U_MM, "Midiamax, DOU Extra traz decreto de regulamentação do fim da 6x1", "secundaria", "so_snippet", "midiamax"),
 S("pl", U_PL, "Pleno.News, Lula assina decreto com regras do fim da escala 6x1", "secundaria", "so_snippet", "pleno"),
 S("me", U_ME, "Mercado & Consumo, DOU Extra traz decreto de regulamentação do fim da 6x1", "secundaria", "so_snippet", "mercadoeconsumo"),
 S("jota", U_JOTA, "JOTA, Senado aprova PEC que impõe fim da escala 6x1", "secundaria", "so_snippet", "jota"),
 S("ata", U_ATA, "Banco Central, Ata do Copom 282 (3 e 4/11/2026)", "primaria", "resumo_ferramenta", "bcb"),
]
E = lambda s, sup, how: {"source_id": s, "support": sup, "how": how}
C = lambda i, claim, label, ess, ev: {"id": i, "claim": claim, "label": label, "essential": ess, "evidence": ev}
claims = [
 C("t1", "A Emenda Constitucional 141 existe: foi promulgada em 16/10/2026 e publicada na edição extra do Diário Oficial da União de 16/10/2026.", "fato", True,
   [E("ec", "apoia", "Texto no Planalto traz 'Emenda Constitucional nº 141, de 16 de outubro de 2026' e publicação no DOU de 16.10.2026 (leitura por resumo de ferramenta; título também aparece literal em trecho de busca)."),
    E("lex", "apoia", "Trecho: 'DOU 16/10/2026 – Edição Extra-A'."), E("irib", "apoia", "Trecho: D.O.U. de 16/10/2026, Edição 196-A, Seção 1, Extra A."), E("leg", "apoia", "Base de legislação do Senado lista a EC 141 e sua ementa.")]),
 C("t2", "A emenda altera o art. 7º da Constituição para reduzir a duração máxima semanal do trabalho e prever 2 dias de repouso semanal remunerado, sem redução salarial.", "fato", True,
   [E("ec", "apoia", "Ementa e art. 1º, conforme resumo do texto oficial."), E("leg", "apoia", "Ementa idêntica no trecho da base do Senado.")]),
 C("t3", "O novo texto permanente fixa a jornada normal em no máximo 8 horas diárias e 40 horas semanais (art. 7º, XIII), mantidas a compensação e a redução por acordo coletivo.", "fato", True,
   [E("ec", "apoia", "Art. 1º, inciso XIII, conforme resumo do texto oficial.")]),
 C("t4", "O repouso semanal remunerado passa a ser de 2 dias, um deles preferencialmente aos domingos (art. 7º, XV).", "fato", True,
   [E("ec", "apoia", "Art. 1º, inciso XV, conforme resumo do texto oficial."), E("sen", "apoia", "Agência Senado descreve dois dias de descanso semanal.")]),
 C("t5", "Dois meses após a publicação, a jornada normal não pode passar de 42 horas semanais; um ano depois desse prazo, de 40 horas (art. 6º).", "fato", True,
   [E("ec", "apoia", "Art. 6º, incisos I e II."), E("pn", "apoia", "Planalto: duas etapas, 42 h em dois meses e 40 h em 14 meses."), E("lex", "apoia", "Trecho do DOU: 'I - 2 (dois) meses após a publicação... 42 (quarenta e duas) horas semanais'.")]),
 C("t6", "A primeira etapa (42 horas e dois dias de descanso) começa em 16/12/2026.", "fato", True,
   [E("ec", "apoia", "Dois meses contados de 16/10/2026 (data de publicação) resultam em 16/12/2026; a data é cálculo do prazo, não vem escrita no texto."),
    E("cr", "apoia", "Canal Rural, ao noticiar o decreto: primeira etapa em 16 de dezembro."), E("mm", "apoia", "Midiamax: primeira etapa em 16 de dezembro."), E("sen", "apoia", "Agência Senado informa 16/12/2026."),
    E("ab", "contradiz", "Agência Brasil informa 15/12/2026 (contagem de 60 dias corridos); divergência resolvida pelo texto oficial, que fala em dois meses.")]),
 C("t7", "A segunda etapa (40 horas) começa em 16/12/2027, um ano após a primeira.", "fato", True,
   [E("ec", "apoia", "Art. 6º, II: um ano após o prazo do inciso I (cálculo da data)."), E("cr", "apoia", "Canal Rural: 'doze meses depois, a jornada cai para 40 horas'.")]),
 C("t8", "A redução da jornada e o descanso adicional valem para contratos vigentes, sem redução salarial nominal, proporcional ou outra, inclusive em pisos salariais (art. 2º).", "fato", True,
   [E("ec", "apoia", "Art. 2º, conforme resumo do texto oficial.")]),
 C("t9", "Cláusulas de acordos e convenções coletivas incompatíveis com a emenda deixam de produzir efeitos 2 meses após a publicação (art. 3º).", "fato", True,
   [E("ec", "apoia", "Art. 3º, conforme resumo do texto oficial.")]),
 C("t10", "Empregados com diploma de nível superior e salário mensal de ao menos 2,5 vezes o teto do RGPS ficam fora das regras de duração e controle de jornada, salvo opção do empregador ou previsão em acordo coletivo; o inciso XV continua valendo; empregados públicos não entram na exceção (art. 8º).", "fato", False,
   [E("ec", "apoia", "Art. 8º e § 1º, conforme resumo do texto oficial.")]),
 C("t11", "Em contratos públicos vigentes com mão de obra direta (incluindo terceirizados), a redução vale após aditivo que preserve o equilíbrio econômico-financeiro, formalizado em até um ano da publicação (art. 9º).", "fato", False,
   [E("ec", "apoia", "Art. 9º e parágrafos, conforme resumo do texto oficial.")]),
 C("t12", "Lei complementar poderá criar medidas transitórias para MEIs, microempresas e empresas de pequeno porte, condicionadas à manutenção do nível de emprego (art. 5º).", "fato", False,
   [E("ec", "apoia", "Art. 5º, conforme resumo do texto oficial; trecho de busca do Planalto confirma a existência do artigo.")]),
 C("t13", "Jornadas já fixadas em 40 horas semanais ou menos não sofrem redução proporcional (art. 4º).", "fato", False,
   [E("ec", "apoia", "Art. 4º, conforme resumo do texto oficial.")]),
 C("t14", "Um decreto publicado em edição extra do DOU em 19/11/2026 regulamenta o fim da 6x1 e fixa divisores de 210 (jornada de 42 h) e 200 (jornada de 40 h) para o cálculo do salário-hora.", "fato", True,
   [E("cr", "apoia", "Canal Rural (resumo): decreto de 19/11, divisores 210 e 200, abrangência de urbanos, rurais e domésticos."), E("mm", "apoia", "Midiamax: edição extra do DOU na quinta-feira, 19."),
    E("pl", "apoia", "Pleno.News: decreto publicado em 19/11/2026."), E("me", "apoia", "Mercado & Consumo: divisores 210 e 200.")]),
 C("t15", "O Senado aprovou a PEC em 14/10/2026, por 75 votos a 1 nos dois turnos.", "fato", False,
   [E("sen", "apoia", "Agência Senado (leitura parcial)."), E("jota", "apoia", "JOTA (trecho de busca).")]),
 C("t16", "Cerca de 14,8 a 14,9 milhões de trabalhadores estão na escala 6x1, segundo o governo e a Agência Senado.", "fato", False,
   [E("pn", "apoia", "Planalto: 14,9 milhões."), E("sen", "apoia", "Agência Senado: cerca de 14,8 milhões.")]),
 C("t17", "A ata do Copom de novembro cita o fim da escala 6x1 entre os choques de oferta, pelo efeito sobre custos do trabalho.", "fato", False,
   [E("ata", "apoia", "Parágrafo 10, item (iii), conforme leitura por resumo de ferramenta.")]),
 C("t18", "Antes da emenda, o limite constitucional de jornada era de 44 horas semanais.", "fato", False,
   [E("pn", "apoia", "Planalto: queda de 44 para 42 horas."), E("cr", "apoia", "Canal Rural: redução de 44 para 42 horas.")]),
 C("t19", "O número da PEC de origem é 221/2019.", "fato", False,
   [E("sen", "apoia", "Agência Senado associa a emenda à PEC 221/2019; não consta do texto da emenda lido.")]),
]
informe = {"title": "Escala 6x1 acaba em etapas: o que a Emenda Constitucional 141 muda e quando", "category": "trab",
 "summary": "A Emenda Constitucional 141, promulgada em 16 de outubro de 2026, acaba com a escala 6x1: garante dois dias de descanso semanal remunerado e reduz a jornada máxima em duas etapas, sem cortar salário. A primeira etapa, de 42 horas, começa em 16 de dezembro de 2026; a segunda, de 40 horas, em 16 de dezembro de 2027.",
 "facts": [
  "Texto oficial: a EC 141 foi promulgada em 16/10/2026, publicada em edição extra do DOU na mesma data, e altera o art. 7º da Constituição.",
  "A nova redação fixa jornada normal de no máximo 8 horas por dia e 40 por semana, e repouso semanal remunerado de 2 dias, um deles preferencialmente aos domingos.",
  "Transição: 42 horas semanais dois meses após a publicação (16/12/2026) e 40 horas um ano depois (16/12/2027).",
  "Nenhuma redução salarial, inclusive de pisos, nos contratos vigentes.",
  "Cláusulas coletivas incompatíveis perdem efeito dois meses após a publicação.",
  "Um decreto de 19/11/2026 regulamenta o cálculo da hora de trabalho (divisor 210 para 42 horas e 200 para 40 horas).",
  "A divergência de data entre fontes (15 ou 16/12) foi resolvida pelo texto oficial: o prazo é de dois meses, o que leva a 16/12/2026."],
 "context": "A escala 6x1 (seis dias de trabalho e um de descanso) decorria do limite constitucional de 44 horas semanais. A emenda reduz esse limite de forma gradual e amplia o descanso semanal.",
 "relevance": "O governo e a Agência Senado estimam cerca de 14,8 a 14,9 milhões de trabalhadores na escala 6x1. Empresas precisam reorganizar escalas a partir de 16 de dezembro.",
 "impacts": ["Empresas devem adequar escalas e folgas já em dezembro de 2026.", "Setores com funcionamento diário dependem de acordos coletivos e de compensações dentro dos limites do texto.", "Pequenos negócios podem ter regras transitórias por lei complementar ainda não editada.", "O Banco Central cita o fim da 6x1 entre os choques de oferta que monitora na ata do Copom."],
 "published_date": "2026-10-16", "event_date": "2026-10-16", "upcoming_event": "2026-12-16",
 "sources": [{"title": s["title"], "url": s["url"], "reading": s["acesso"]} for s in sources],
 "verification": {"status": "nao_verificada", "note": "Texto da emenda lido no site do Planalto por ferramenta que devolve resumo, com trechos literais de busca do mesmo texto. Fontes secundárias corroboram prazos e decreto."}}
entenda = open("content/trab_entenda.md", encoding="utf-8").read()
roteiro = open("content/trab_roteiro.md", encoding="utf-8").read()
r = matutil.save("cf62259d2b70f8d1", informe, sources, claims, entenda, roteiro, 2, lib.now_utc(), motivo="correção factual com fontes oficiais")
print(r["gravacao"], r["factual"]["ok"], r["fontes"]["erros"], r["editorial"]["erros"], r["estrutural"]["erros"], r["status_item"])

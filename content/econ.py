import os, sys
sys.path.insert(0, "."); sys.path.insert(0, "scripts")
from radar import lib
import matutil
U_ATA = "https://www.bcb.gov.br/content/copom/atascopom/Copom282-not20261104282.pdf"
U_ST = "https://www.bcb.gov.br/en/monetarypolicy/copomstatements"
U_CAL = "https://www.bcb.gov.br/en/about/bcb-calendar?agenda=Reuni%C3%B5es+do+Copom%2CRelat%C3%B3rio+de+Pol%C3%ADtica+Monet%C3%A1ria%2CAtas+e+Comunicados+do+Copom&tituloAgenda=Copom+meetings+Calendar"
U_Q = "https://www.bcb.gov.br/en/financialstability/quotations?ano=2026"
U_NO = "https://www.nomadglobal.com/portal/analises/analise-do-copom-novembro-de-2026"
U_AT = "https://atlaspublico.com.br/bcb/noticias/copom-mantem-selic-em-13-75pct-ao-ano-por-unanimidade-e-ve-99107"
U_MM = "https://monitormercantil.com.br/proxima-reuniao-copom-fomc-2025-2026/"
U_RK = "https://rankia.com.br/proxima-reuniao-copom/"
D = "2026-12-01"
S = lambda i, u, t, tipo, ac, og: {"id": i, "url": u, "title": t, "tipo": tipo, "acesso": ac, "origem": og, "acessado_em": D}
sources = [
 S("ata", U_ATA, "Banco Central, Ata da 282ª reunião do Copom (3 e 4/11/2026)", "primaria", "resumo_ferramenta", "bcb"),
 S("st", U_ST, "Banco Central, Comunicados do Copom (282ª reunião)", "primaria", "so_snippet", "bcb"),
 S("cal", U_CAL, "Banco Central, Calendário do BCB: reuniões do Copom", "primaria", "so_snippet", "bcb"),
 S("quo", U_Q, "Banco Central, Notas e boletins 2026 (decisões do Copom)", "primaria", "so_snippet", "bcb"),
 S("nomad", U_NO, "Nomad, Análise do Copom de novembro de 2026", "secundaria", "so_snippet", "nomad"),
 S("atlas", U_AT, "Atlas Público, Copom mantém Selic em 13,75% por unanimidade", "secundaria", "so_snippet", "atlas"),
 S("mm", U_MM, "Monitor Mercantil, Próxima reunião do Copom e do FOMC", "secundaria", "so_snippet", "monitor-mercantil"),
 S("rk", U_RK, "Rankia, Próxima reunião do Copom e calendário", "secundaria", "so_snippet", "rankia"),
]
E = lambda s, sup, how: {"source_id": s, "support": sup, "how": how}
C = lambda i, claim, label, ess, ev: {"id": i, "claim": claim, "label": label, "essential": ess, "evidence": ev}
claims = [
 C("b1", "O Copom manteve a taxa Selic em 13,75% ao ano.", "fato", True,
   [E("ata", "apoia", "Parágrafo 17: o Copom manteve a Selic em 13,75% a.a. (leitura por resumo de ferramenta; trecho literal da ata também aparece em busca)."), E("st", "apoia", "Comunicado oficial: 'Copom decided to maintain the Selic rate at 13.75% p.a'."), E("nomad", "apoia", "Nomad."), E("atlas", "apoia", "Atlas Público.")]),
 C("b2", "A decisão foi tomada na 282ª reunião, em 3 e 4 de novembro de 2026, e divulgada em 4/11/2026.", "fato", True,
   [E("ata", "apoia", "Capa da ata: 282ª reunião, 3 e 4 de novembro de 2026."), E("st", "apoia", "Comunicado com data de publicação 11/04/2026 (formato mês/dia)."), E("atlas", "apoia", "Atlas: decisão em 4 de novembro, reunião 282.")]),
 C("b3", "A decisão foi unânime: os sete membros votaram pela manutenção (Galípolo, Aquino Santos, Vivan, Moreira Correa, Schneider David, Picchetti e Teixeira).", "fato", True,
   [E("ata", "apoia", "Parágrafo 19 lista os sete votos a favor; o texto não usa a palavra 'unanimidade'."), E("nomad", "apoia", "Nomad: 'decisão unânime'."), E("atlas", "apoia", "Atlas: por unanimidade.")]),
 C("b4", "A ata lista quatro choques de oferta: petróleo (conflitos no Oriente Médio), El Niño, o fim da escala 6x1 e a depreciação cambial; sobre a 6x1, cita o efeito nos custos do trabalho.", "fato", True,
   [E("ata", "apoia", "Parágrafo 10, itens de (i) a (iv), conforme leitura por resumo de ferramenta.")]),
 C("b5", "A próxima reunião do Copom será em 8 e 9 de dezembro de 2026, com a decisão no segundo dia.", "fato", True,
   [E("cal", "apoia", "Calendário oficial do BC: reunião em 8/12 (dia 1) e 9/12 (dia 2)."), E("mm", "apoia", "Monitor Mercantil lista 8 e 9 de dezembro."), E("rk", "apoia", "Rankia: reunião de 8 e 9 de dezembro.")]),
 C("b6", "A projeção de inflação do Copom para o segundo trimestre de 2028, atual horizonte relevante, subiu para 3,5% no cenário de referência.", "fato", False,
   [E("ata", "apoia", "Parágrafo 3 e trecho literal da ata."), E("st", "apoia", "Comunicado em inglês: 3.5% para o 2T/2028.")]),
 C("b7", "As expectativas do Focus para a inflação de 2026 e 2027 estão em 5,2% e 4,8%, distanciando-se da meta.", "fato", False,
   [E("ata", "apoia", "Trecho literal da ata: 'situando-se em 5,2% e 4,8%, respectivamente'.")]),
 C("b8", "O Copom diz que não reagirá aos efeitos primários dos choques de oferta, mas acompanhará de perto os efeitos de segunda ordem e responderá com firmeza se eles surgirem.", "fato", False,
   [E("ata", "apoia", "Parágrafo 16, conforme leitura por resumo de ferramenta.")]),
 C("b9", "A manutenção interrompeu uma sequência de cortes de 0,25 ponto percentual na Selic em 2026.", "fato", False,
   [E("quo", "apoia", "Títulos de comunicados do BC: reduções para 14,75%, 14,50%, 14,25% e 14,00%."), E("rk", "apoia", "Rankia: Selic de 13,75% 'após cinco cortes de 0,25 ponto em 2026'."), E("nomad", "apoia", "Nomad: decisão interrompeu a sequência de cortes.")]),
 C("b10", "Citar o fim da 6x1 como choque de oferta descreve efeito sobre custos; não equivale a uma avaliação do Banco Central de que a medida seja inadequada.", "interpretacao", False,
   [E("ata", "contexto", "O texto lista a 6x1 entre os choques, sem juízo de valor sobre a medida.")]),
]
informe = {"title": "Copom mantém a Selic em 13,75% e cita o fim da escala 6x1 entre os choques de oferta", "category": "eco",
 "summary": "O Copom manteve a Selic em 13,75% ao ano, por unanimidade, na reunião de 3 e 4 de novembro de 2026, interrompendo uma sequência de cortes. A ata lista quatro choques de oferta, entre eles o fim da escala 6x1, e o comitê diz que acompanhará os efeitos de segunda ordem. A próxima reunião é em 8 e 9 de dezembro.",
 "facts": [
  "O Copom manteve a Selic em 13,75% ao ano na 282ª reunião (3 e 4/11/2026), com votos dos sete membros a favor (ata, parágrafos 17 e 19).",
  "A projeção do Copom para a inflação no 2º trimestre de 2028 subiu para 3,5% no cenário de referência.",
  "O Focus projeta inflação de 5,2% em 2026 e 4,8% em 2027, segundo a ata.",
  "Choques de oferta citados na ata: petróleo (Oriente Médio), El Niño, fim da escala 6x1 (custos do trabalho) e depreciação cambial.",
  "O comitê diz que não reagirá aos efeitos primários desses choques, mas monitorará os de segunda ordem.",
  "Próxima reunião: 8 e 9 de dezembro de 2026, com decisão no dia 9 (calendário do BC)."],
 "context": "A Selic é a taxa básica de juros da economia. O Copom decide a meta da Selic a cada cerca de 45 dias, com o objetivo de levar a inflação à meta fixada pelo Conselho Monetário Nacional.",
 "relevance": "A Selic influencia o custo do crédito, os financiamentos e o rendimento da renda fixa. A decisão de dezembro será a última do ano.",
 "impacts": ["Crédito e financiamentos seguem caros enquanto a Selic permanece alta.", "A decisão de 9 de dezembro mostrará se o comitê retoma, mantém ou ajusta o ritmo.", "A leitura do BC sobre choques de oferta influencia as expectativas de mercado."],
 "published_date": "2026-11-04", "event_date": "2026-11-04", "upcoming_event": "2026-12-09",
 "sources": [{"title": s["title"], "url": s["url"], "reading": s["acesso"]} for s in sources],
 "verification": {"status": "nao_verificada", "note": "Ata lida por ferramenta que devolve resumo, com trechos literais de busca. Comunicado e calendário do BC vistos apenas em trechos de busca."}}
r = matutil.save("7b687595cec21a34", informe, sources, claims, open("content/econ_entenda.md", encoding="utf-8").read(), open("content/econ_roteiro.md", encoding="utf-8").read(), 2, lib.now_utc(), motivo="correção factual com fontes oficiais")
print(r["gravacao"], r["factual"]["ok"], r["fontes"]["erros"], r["editorial"]["erros"], r["estrutural"]["erros"], r["status_item"])

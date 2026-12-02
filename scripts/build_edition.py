#!/usr/bin/env python3
"""Monta a edição (imutável por versão) a partir de itens, fila e materiais. Uso: build_edition.py DATA_RAW DATA_EDICAO [now]"""
import glob, json, math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from radar import lib, reliability as rel
MOTIVO = sys.argv[sys.argv.index("--motivo") + 1] if "--motivo" in sys.argv else None
ARGS = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and not (MOTIVO and sys.argv[i - 1] == "--motivo")]; PROD = "--producao" in sys.argv
raw_date, ed_date = ARGS[0], ARGS[1]
now = lib.parse_iso(ARGS[2]) if len(ARGS) > 2 else lib.now_utc()
it = lib.read_json(f"data/items/{raw_date}/items.json", {"items": [], "duplicates": [], "events": []}); q = lib.Queue("state/queue.json")
def _ev(d):
    try: return rel.evaluate(d)
    except Exception: return None  # rascunho incompleto: ainda não avaliável
mats = {}
for d in glob.glob("data/materials/*"):
    if rel.latest_roteiro(d)[0] and (e := _ev(d)): mats[os.path.basename(d)] = e
# Fila é persistente e atravessa a meia-noite: um item enfileirado em 01/12 e fechado em 02/12 não está no items.json de 02/12.
# O dado do item vem de qualquer data (a mais recente vence), depois dos metadados gravados na fila, depois do informe.
rows = {}
for f in sorted(glob.glob("data/items/*/items.json")):
    for r in lib.read_json(f, {"items": []})["items"]: rows[r["id"]] = r
# itens que já saíram em edição de data anterior não voltam (o dia seguinte começa limpo, mas pendentes continuam)
ja_publicados = set()
for d in sorted(glob.glob("data/editions/*")):
    if os.path.basename(d) < ed_date:
        v = lib.latest_version("data", os.path.basename(d))
        if v: ja_publicados |= {i["id"] for i in lib.read_json(lib.edition_path("data", os.path.basename(d), v))["items"] if i.get("queue_state") in ("concluido", "bloqueado")}
items = []
for k, v in sorted(q.d["items"].items(), key=lambda kv: -kv[1]["priority"]):
    if v["state"] == "descartado" or (k in ja_publicados and v["state"] in ("concluido", "bloqueado")): continue
    r = rows.get(k) or {}; meta = v.get("meta") or {}; inf = lib.read_json(f"data/materials/{k}/informe.json", None)
    title = (inf or {}).get("title") or r.get("title") or meta.get("title") or f"Item {k} (dados de origem indisponíveis)"
    category = (inf or {}).get("category") or r.get("category") or meta.get("category") or "tec"
    completo = k in mats and v["state"] in ("concluido", "bloqueado")  # rascunho de lote em andamento NUNCA aparece como material pronto
    estado = "completo" if completo else ("rascunho" if k in mats else "pendente")
    items.append({"id": k, "rank": len(items) + 1, "category": category, "title": title, "score": r.get("score", meta.get("score", v["priority"])),
                  "origem_data": meta.get("date"), "material_state": estado, "queue_state": v["state"], "queue_stage": v.get("stage", "informe"),
                  "gravacao": mats[k]["gravacao"]["estado"] if completo else "sem_material",
                  "aprovacao_humana": mats[k]["aprovacao_humana"]["estado"] if completo else None,
                  "leitura_min": math.ceil(mats[k]["editorial"]["palavras_entenda"] / 200) if completo else None,
                  "roteiro_min": round(mats[k]["editorial"]["palavras_roteiro"] / 150, 1) if completo else None,
                  "verificacao": mats[k]["status_item"] if completo else None})
done = sum(i["material_state"] == "completo" for i in items)
prev_v = lib.latest_version("data", ed_date); prev = lib.read_json(lib.edition_path("data", ed_date, prev_v)) if prev_v else None
aptos = sum(i["gravacao"] == "apto" for i in items)
ed = {"date": ed_date, "version": prev_v + 1, "status": "previa_poc", "generated_at": lib.iso(now),
      "publish_at": f"{ed_date}T11:00:00Z",  # 08h00 em Brasília (UTC-3)
      "summary": "Edição prévia da POC com três acontecimentos reais, revisados contra fontes oficiais: o adiamento do próximo modelo da Anthropic, a manutenção da Selic em 13,75% e a Emenda Constitucional 141, que acaba com a escala 6x1 em etapas a partir de 16/12. O Banco Central cita o fim da 6x1 entre os choques de oferta e decide a Selic de novo em 9/12.",
      "alerts": ["Edição de prova de conceito: o coletor RSS ainda não rodou em nuvem; os itens vieram de busca na web.",
                 "Documentos primários foram lidos por ferramenta que devolve resumo, não integralmente.",
                 "Material de IA: escrito por modelo da empresa citada; ver aviso de conflito de interesse.",
                 "Revisão humana do conteúdo pendente: avaliação do usuário."],
      "counts": {"coletados": len(it["items"]) + len(it["duplicates"]), "duplicatas": len(it["duplicates"]), "unicos": len(it["items"]), "acontecimentos": len(it["events"]), "na_fila": len(items),
                 "com_material": sum(i["material_state"] == "completo" for i in items), "pendentes": sum(i["material_state"] != "completo" for i in items),
                 "aptos_gravacao": aptos, "liberados_para_gravar": sum(i["gravacao"] == "apto" and i["aprovacao_humana"] == "aprovada" for i in items), "bloqueados": sum(i["gravacao"] == "bloqueado" for i in items)},
      "consumo": {"tipo": "nao_medido", "nota": "Sem medição nesta sessão; ver relatório de testes."}, "items": items}
if prev: ed["changelog"] = prev.get("changelog", []) + [{"version": prev_v + 1, "at": lib.iso(now), "reason": "Correção factual dos três materiais com fontes primárias; resolvida a data de início de 16/12; removida a alegação não confirmada sobre a OpenAI."}]
if PROD:
    pend = ed["counts"]["pendentes"]; blq = ed["counts"]["bloqueados"]; n = len(items)
    ed["status"] = "completa" if (n and not pend and not blq) else "parcial"
    ed["summary"] = f"Edição de {ed_date[8:10]}/{ed_date[5:7]}: {ed['counts']['com_material']} de {n} notícias com material, {aptos} aptas para gravação. Destaques: " + "; ".join(i["title"] for i in items[:3] if i["material_state"] == "completo") + "."
    ed["alerts"] = [a for a in (f"Edição parcial: {pend} item(ns) ainda sem material." if pend else None, f"{blq} material(is) bloqueado(s) para gravação por falta de sustentação factual." if blq else None, "Revisão humana do conteúdo pendente: sua avaliação.") if a]
    if prev and all(prev.get(k) == ed.get(k) for k in ("status", "counts")) and [(i["id"], i["material_state"], i["gravacao"]) for i in prev["items"]] == [(i["id"], i["material_state"], i["gravacao"]) for i in items]:
        print("sem mudanças desde a versão", prev_v, "- nada a gravar"); sys.exit(0)
    ed["changelog"] = (prev.get("changelog", []) if prev else []) + ([{"version": prev_v + 1, "at": lib.iso(now), "reason": MOTIVO or "Fechamento editorial automático."}] if prev else [])
print(lib.save_edition("data", ed))

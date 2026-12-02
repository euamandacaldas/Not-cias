#!/usr/bin/env python3
"""Normaliza -> dedupe (4 níveis) -> gate de atualidade -> pontua -> enfileira. Sem IA."""
import json, sys, os, glob
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from radar import lib
date = sys.argv[1] if len(sys.argv) > 1 else "2026-12-01"
now = lib.parse_iso(sys.argv[2]) if len(sys.argv) > 2 else lib.now_utc()
cfg = lib.read_json("config/weights.json"); cats = lib.read_json("config/categories.json")
raw = [i for f in sorted(glob.glob(f"data/raw/{date}/*.json")) for i in lib.read_json(f)["items"]]
schema = lib.load_schema("raw_item"); bad = []
for i in raw:
    e = lib.validate({k: v for k, v in i.items() if k != "category"}, schema)
    if e: bad.append((i.get("url"), e))
valid = [i for i in raw if not any(i.get("url") == b[0] for b in bad)]
kept, dups, events = lib.dedupe(valid)
q = lib.Queue("state/queue.json", cfg["lease_s"], cfg["max_attempts"]); rows = []
for it in kept:
    fresh, why = lib.is_fresh(it, now, cfg["max_age_h"], cfg["upcoming_days"])
    s, parts = lib.score(it, cats[it["category"]]["keywords"], cfg, True, now)
    rows.append({"id": it["id"], "category": it["category"], "title": it["title"], "score": s, "parts": parts, "fresh": fresh, "fresh_reason": why, "event_id": it["event_id"], "url": it["canonical_url"]})
    rows[-1]["eligible"] = bool(fresh and s >= 50)
best = {}
for r in rows:  # um representante por acontecimento; os demais viram fontes complementares
    if r["eligible"] and (r["event_id"] not in best or r["score"] > best[r["event_id"]]["score"]): best[r["event_id"]] = r
for r in best.values(): q.enqueue(r["id"], r["score"], meta={"date": date, "title": r["title"], "category": r["category"], "score": r["score"], "url": r["url"]})
lib.atomic_write(f"data/items/{date}/items.json", {"items": rows, "duplicates": dups, "events": events, "invalid": [{"url": u, "errors": e} for u, e in bad]})
print(json.dumps({"brutos": len(raw), "invalidos": len(bad), "unicos": len(kept), "duplicatas": len(dups), "eventos": len(events), "fila": q.counts(), "reprovados_atualidade": [r["title"][:50] for r in rows if not r["fresh"]]}, ensure_ascii=False, indent=1))

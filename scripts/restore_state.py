#!/usr/bin/env python3
"""Recuperação: reconstrói state/queue.json a partir de dados derivados (itens elegíveis + materiais existentes).
Uso: restore_state.py [--force]. Sem --force, só age se o arquivo estiver ausente ou corrompido. O arquivo ruim é preservado como .corrupt.*"""
import glob, json, os, shutil, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from radar import lib, reliability as rel
force = "--force" in sys.argv; p = "state/queue.json"
bom = False
if os.path.exists(p):
    try: bom = isinstance(lib.read_json(p)["items"], dict)
    except Exception: bom = False
if bom and not force: print("fila íntegra; nada a fazer"); sys.exit(0)
if os.path.exists(p): shutil.copy(p, f"{p}.corrupt.{int(time.time())}")
cfg = lib.read_json("config/weights.json"); q = {"items": {}}
mats = {os.path.basename(d) for d in glob.glob("data/materials/*") if rel.latest_roteiro(d)[0]}
melhores = {}
for f in sorted(glob.glob("data/items/*/items.json")):
    for r in lib.read_json(f)["items"]:
        if r.get("eligible") and (r["event_id"] not in melhores or r["score"] > melhores[r["event_id"]]["score"]): melhores[r["event_id"]] = r
for r in melhores.values():
    q["items"][r["id"]] = {"state": "concluido" if r["id"] in mats else "pendente", "priority": r["score"], "stage": "informe", "attempts": 0, "lease_until": None, "error": None}
for m in mats - set(q["items"]): q["items"][m] = {"state": "concluido", "priority": 0, "stage": "informe", "attempts": 0, "lease_until": None, "error": None}
lib.atomic_write(p, q); print("fila reconstruída:", lib.Queue(p).counts())

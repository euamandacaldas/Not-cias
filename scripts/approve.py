#!/usr/bin/env python3
"""Aprovação humana para gravação (ato seu, separado das checagens automáticas). Uso: approve.py ID --por "Seu nome" [--now ISO]
Só aprova material tecnicamente apto e factualmente verificado; vale somente para a versão de roteiro atual. Para revogar, apague aprovacao.json."""
import argparse, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from radar import lib, reliability as rel
ap = argparse.ArgumentParser(); ap.add_argument("id"); ap.add_argument("--por", required=True); ap.add_argument("--now"); ap.add_argument("--root", default="data/materials"); a = ap.parse_args()
d = f"{a.root}/{a.id}"; ev = rel.evaluate(d)
if ev["gravacao"]["estado"] != "apto": sys.exit("recusado: material não está apto (" + "; ".join(ev["gravacao"]["motivos"])[:300] + ")")
lib.atomic_write(f"{d}/aprovacao.json", {"roteiro": ev["roteiro"], "aprovado_por": a.por, "aprovado_em": lib.iso(lib.parse_iso(a.now) if a.now else lib.now_utc())}); print("aprovado:", a.id, ev["roteiro"])

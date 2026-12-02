#!/usr/bin/env python3
"""Registra em state/published.json a PRIMEIRA publicação de cada edição (para medir atraso) e a versão já implantada por modo (evita redeploy redundante).
Uso: record_publication.py DATA VERSAO MODO [--now ISO]"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from radar import lib
date, ver, modo = sys.argv[1], int(sys.argv[2]), sys.argv[3]; now = lib.parse_iso(sys.argv[5]) if len(sys.argv) > 5 and sys.argv[4] == "--now" else lib.now_utc()
r = lib.read_json("state/published.json", {}); e = r.setdefault(date, {"deploys": {}})
if not modo.startswith("shell"): e.setdefault("first_published_at", lib.iso(now)); e["deploys"][modo] = ver
lib.atomic_write("state/published.json", r); print(r[date])

#!/usr/bin/env python3
"""Espera até HH:MM UTC (no máximo --max segundos). Se já passou, sai na hora. Uso: wait_until.py 11:00 [--max 900]"""
import datetime as dt, sys, time
h, m = map(int, sys.argv[1].split(":")); mx = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 900
alvo = dt.datetime.now(dt.timezone.utc).replace(hour=h, minute=m, second=0, microsecond=0); falta = (alvo - dt.datetime.now(dt.timezone.utc)).total_seconds()
if falta > 0: print(f"aguardando {min(falta, mx):.0f}s até {sys.argv[1]} UTC"); time.sleep(min(falta, mx))
else: print("horário já alcançado; atraso do agendador de", round(-falta / 60), "min")

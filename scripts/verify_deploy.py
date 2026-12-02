#!/usr/bin/env python3
"""Verificação anônima pós-deploy. Uso: verify_deploy.py MODO URL. Sai com erro se houver exposição (o workflow então falha e a casca deve ser reimplantada)."""
import json, os, sys, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from deploy_guard import protegido_por_access, status_anonimo
def get(url):
    try: r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "RADAR-verify/1"}), timeout=20); return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, b""
def verificar(modo, base, sonda=status_anonimo, baixar=get):
    base = base.rstrip("/")
    if modo == "plain": ok, res = protegido_por_access(base, sonda); return ok, f"Access: {res}"
    if modo in ("encrypted", "shell-encrypted"):
        st, _ = baixar(base + "/data.json"); st2, raw = baixar(base + "/data.enc.json")
        try: j = json.loads(raw); cifrado = {"ct", "iv", "salt"} <= set(j) and "current" not in j
        except Exception: cifrado = False
        return (st != 200 and st2 == 200 and cifrado), f"/data.json={st}; /data.enc.json={st2}; cifrado={cifrado}"
    st, raw = baixar(base + "/data.json")
    try: j = json.loads(raw) if st == 200 else {}; vazio = j.get("shell") is True and j.get("current") is None
    except Exception: vazio = False
    return (st != 200 or vazio), f"/data.json={st}; vazio={vazio}"
if __name__ == "__main__":
    ok, why = verificar(sys.argv[1], sys.argv[2]); print(("OK " if ok else "FALHA ") + why); sys.exit(0 if ok else 1)

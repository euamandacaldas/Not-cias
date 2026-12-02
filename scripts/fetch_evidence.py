#!/usr/bin/env python3
"""Baixa DIRETAMENTE as fontes primárias de materiais em domínio crítico (legislação, saúde, ciência) e grava a evidência
(texto extraído + SHA-256) em data/materials/<id>/evidencias/. Roda no GitHub Actions (tem rede), nunca por IA.
Uso: fetch_evidence.py [--item ID] [--root data/materials] [--now ISO] [--todas]"""
import argparse, hashlib, html.parser, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from radar import lib, reliability as rel
MAX = 3_000_000; UA = "RADAR-pessoal/0.2 (+evidencia)"
class T(html.parser.HTMLParser):
    def __init__(s): super().__init__(); s.o = []; s.skip = 0
    def handle_starttag(s, t, a): s.skip += t in ("script", "style", "noscript")
    def handle_endtag(s, t): s.skip -= (t in ("script", "style", "noscript") and s.skip > 0)
    def handle_data(s, d):
        if not s.skip: s.o.append(d)
def baixar(url):
    r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30); raw = r.read(MAX + 1)
    return r.status, (r.headers.get("Content-Type") or ""), raw[:MAX], len(raw) > MAX
def texto(raw, ctype):
    s = raw.decode("utf-8", "ignore")
    if "html" in ctype.lower() or s.lstrip().lower().startswith(("<!doctype", "<html")):
        p = T(); p.feed(s); s = " ".join(p.o)
    return re.sub(r"[ \t\r\f\v]+", " ", re.sub(r"\n\s*\n+", "\n", s)).strip()
def processar(d, now, fetch=baixar):
    inf = lib.read_json(f"{d}/informe.json"); chk = lib.read_json(f"{d}/checagem.json"); res = []
    if not rel.dominios_criticos(inf): return res
    for s in chk["sources"]:
        if s["tipo"] != "primaria" or (s.get("evidencia") and rel.evidencia_direta(d, s)[0]): continue
        try:
            st, ct, raw, cortado = fetch(s["url"]); tx = texto(raw, ct)
            if st != 200 or len(tx) < 1500: res.append((s["id"], f"conteúdo insuficiente (HTTP {st}, {len(tx)} caracteres): não vale como evidência")); continue
            os.makedirs(f"{d}/evidencias", exist_ok=True); rel_p = f"evidencias/{s['id']}.txt"; b = tx.encode("utf-8"); open(f"{d}/{rel_p}", "wb").write(b)
            s["evidencia"] = {"arquivo": rel_p, "sha256": hashlib.sha256(b).hexdigest(), "obtido_em": lib.iso(now), "via": "github_actions_http_get"}
            s["acesso"] = "parcial" if cortado else "integral"; s["acessado_em"] = lib.iso(now); res.append((s["id"], "evidência gravada (" + s["acesso"] + ")"))
        except Exception as e: res.append((s["id"], f"falha: {type(e).__name__}: {str(e)[:120]}"))
    chk["history"].append({"at": lib.iso(now), "event": "evidência direta buscada: " + "; ".join(f"{a}: {b}" for a, b in res)}); lib.atomic_write(f"{d}/checagem.json", chk)
    rel.sync_status(d, now, "revalidação após evidência direta"); return res
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--item"); ap.add_argument("--root", default="data/materials"); ap.add_argument("--now"); ap.add_argument("--todas", action="store_true"); a = ap.parse_args()
    now = lib.parse_iso(a.now) if a.now else lib.now_utc(); q = lib.read_json("state/queue.json", {"items": {}})["items"]
    ids = [a.item] if a.item else [k for k, v in q.items() if (a.todas or v.get("stage") == "checagem") and v["state"] not in ("descartado",) and os.path.isdir(f"{a.root}/{k}")]
    for k in ids:
        for sid, msg in processar(f"{a.root}/{k}", now): print(k, sid, msg)

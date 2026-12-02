#!/usr/bin/env python3
"""Descoberta e validação de feeds (para rodar no GitHub Actions, onde há rede).
Para cada candidata: testa os 'feed_hints', depois procura <link rel="alternate"> na página inicial. Registra disponibilidade,
código HTTP, validade, formato, data da última publicação, tempo de resposta, erros e status.
Somente feed efetivamente validado vira 'operacional'; o resto permanece 'candidata'. Nenhum endereço é presumido verdadeiro.
Uso: discover_sources.py [--max-age-dias 45] [--saida state/source_discovery.json]"""
import argparse, html.parser, os, sys, time, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
from radar import lib
import collect
UA = "RADAR-pessoal/0.2 (descoberta de feeds; contato: dono do repositório)"

class Alt(html.parser.HTMLParser):
    def __init__(s, base): super().__init__(); s.base, s.found = base, []
    def handle_starttag(s, tag, attrs):
        a = dict(attrs)
        if tag == "link" and "alternate" in (a.get("rel") or "").lower() and (a.get("type") or "").lower() in ("application/rss+xml", "application/atom+xml") and a.get("href"):
            s.found.append(urllib.parse.urljoin(s.base, a["href"]))

def http_get(url, timeout=20):
    t0 = time.time(); req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/atom+xml, text/xml, text/html;q=0.8"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: body = r.read(2_000_000); return {"http": r.status, "ctype": r.headers.get("Content-Type", ""), "body": body, "ms": int((time.time() - t0) * 1000), "erro": None}
    except urllib.error.HTTPError as e: return {"http": e.code, "ctype": "", "body": b"", "ms": int((time.time() - t0) * 1000), "erro": f"HTTPError {e.code}"}
    except Exception as e: return {"http": None, "ctype": "", "body": b"", "ms": int((time.time() - t0) * 1000), "erro": f"{type(e).__name__}: {e}"[:160]}

def avaliar(url, cand, now, max_age_dias, get=http_get):
    r = get(url); out = {"url": url, "http": r["http"], "ms": r["ms"], "erro": r["erro"], "formato": None, "itens": 0, "ultima_publicacao": None, "valido": False, "motivo": None}
    if r["erro"] or r["http"] != 200: out["motivo"] = r["erro"] or f"HTTP {r['http']}"; return out
    try: its = collect.parse_feed(r["body"], {"id": cand["id"], "category": cand["category"], "reliability": cand["reliability"]})
    except Exception as e: out["motivo"] = f"conteúdo não é feed válido ({type(e).__name__})"; return out
    head = r["body"][:400].lower(); out["formato"] = "atom" if b"<feed" in head else "rss"; out["itens"] = len(its)
    datas = sorted(i["published_at"] for i in its if i["published_at"])
    out["ultima_publicacao"] = datas[-1] if datas else None
    if not its: out["motivo"] = "feed sem itens com título e link"; return out
    if not datas: out["motivo"] = "feed sem datas válidas"; return out
    idade = (now - lib.parse_iso(datas[-1])).total_seconds() / 86400; out["idade_dias"] = round(idade, 1)
    if idade > max_age_dias: out["motivo"] = f"feed desatualizado ({idade:.0f} dias)"; return out
    out["valido"] = True; return out

def descobrir(cand, now, max_age_dias, get=http_get):
    tentativas, urls = [], list(cand.get("feed_hints", []))
    for u in urls:
        a = avaliar(u, cand, now, max_age_dias, get); a["origem"] = "palpite"; tentativas.append(a)
        if a["valido"]: break
    if not any(t["valido"] for t in tentativas):
        pg = get(cand["homepage"]); pagina = {"url": cand["homepage"], "http": pg["http"], "ms": pg["ms"], "erro": pg["erro"]}
        achados = []
        if pg["http"] == 200:
            p = Alt(cand["homepage"])
            try: p.feed(pg["body"].decode("utf-8", "ignore"))
            except Exception as e: pagina["erro"] = f"HTML ilegível: {e}"
            achados = [u for u in dict.fromkeys(p.found) if u not in urls][:4]
        for u in achados:
            a = avaliar(u, cand, now, max_age_dias, get); a["origem"] = "autodescoberta"; tentativas.append(a)
            if a["valido"]: break
    else: pagina = None
    ok = next((t for t in tentativas if t["valido"]), None)
    return {"id": cand["id"], "nome": cand["name"], "categoria": cand["category"], "homepage": cand["homepage"], "status": "operacional" if ok else "candidata",
            "feed_url": ok["url"] if ok else None, "formato": ok["formato"] if ok else None, "ultima_publicacao": ok["ultima_publicacao"] if ok else None, "ms": ok["ms"] if ok else None,
            "pagina_inicial": pagina, "tentativas": tentativas, "termos_de_uso": "nao_verificado", "robots": "nao_verificado",
            "motivo": None if ok else (tentativas[-1]["motivo"] if tentativas else "nenhum feed encontrado na página inicial")}

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--max-age-dias", type=float, default=45); ap.add_argument("--saida", default="state/source_discovery.json"); ap.add_argument("--candidatas", default="config/source_candidates.json")
    a = ap.parse_args(argv); now = lib.now_utc(); cands = lib.read_json(a.candidatas)["candidates"]
    rel = [descobrir(c, now, a.max_age_dias) for c in cands]; op = [r for r in rel if r["status"] == "operacional"]
    cobertura = {}
    for r in op: cobertura[r["categoria"]] = cobertura.get(r["categoria"], 0) + 1
    lib.atomic_write(a.saida, {"executado_em": lib.iso(now), "total": len(rel), "operacionais": len(op), "candidatas": len(rel) - len(op), "cobertura_por_categoria": cobertura, "fontes": rel})
    reg = {c["id"]: c for c in cands}
    lib.atomic_write("state/sources_operational.json", {"atualizado_em": lib.iso(now), "sources": [
        {"id": r["id"], "name": r["nome"], "category": r["categoria"], "feed_url": r["feed_url"], "reliability": reg[r["id"]]["reliability"], "kind": "rss",
         "verification": {"status": "aprovada_automatica", "how": f"feed validado em {lib.iso(now)}: HTTP 200, {r['formato']}, última publicação {r['ultima_publicacao']}", "rss": "validado", "terms": "nao_verificado"}} for r in op]})
    print(f"{len(op)} operacionais de {len(rel)}; cobertura {cobertura}"); return 0
if __name__ == "__main__": sys.exit(main())

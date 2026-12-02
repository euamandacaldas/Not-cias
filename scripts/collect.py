#!/usr/bin/env python3
"""Coletor RSS/Atom (biblioteca padrão). Falha de uma fonte não derruba as demais.
Uso: collect.py [--fixtures DIR] [--date AAAA-MM-DD]. Em produção roda no GitHub Actions."""
import argparse, glob, os, sys, urllib.request, xml.etree.ElementTree as ET, email.utils, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from radar import lib
NS = {"a": "http://www.w3.org/2005/Atom"}

def parse_feed(xml_bytes, source):
    root = ET.fromstring(xml_bytes); out = []
    entries = root.findall(".//item") or root.findall(".//a:entry", NS)
    for e in entries:
        g = lambda t: (e.findtext(t) or e.findtext("a:" + t, namespaces=NS) or "").strip()
        link = g("link") or (e.find("a:link", NS).get("href") if e.find("a:link", NS) is not None else "")
        pub = g("pubDate") or g("published") or g("updated")
        try: pub_iso = lib.iso(email.utils.parsedate_to_datetime(pub)) if pub and "," in pub else (lib.iso(lib.parse_iso(pub)) if pub else None)
        except Exception: pub_iso = None  # data inválida nunca é inventada
        if not (link.startswith("http") and g("title")): continue
        out.append({"source_id": source["id"], "category": source["category"], "reliability": source["reliability"], "title": g("title"),
                    "url": link.replace("http://", "https://", 1), "excerpt": (g("description") or g("summary"))[:400],
                    "published_at": pub_iso, "access": "parcial", "provenance": "rss", "collected_at": lib.iso(lib.now_utc())})
    return out

def run(sources, fetch, date):
    items, runs = [], []
    for s in sources:
        try:
            got = parse_feed(fetch(s), s); items += got; runs.append({"source": s["id"], "ok": True, "n": len(got)})
        except Exception as ex: runs.append({"source": s["id"], "ok": False, "error": f"{type(ex).__name__}: {ex}"[:200]})
    for i in items: i["id"] = lib.item_id(i["url"])
    return items, runs

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--fixtures"); ap.add_argument("--date", default=lib.now_utc().astimezone(lib.BRT).strftime("%Y-%m-%d"))
    a = ap.parse_args(); src = [s for s in lib.read_json("config/sources.json")["sources"] + lib.read_json("state/sources_operational.json", {"sources": []})["sources"] if s.get("feed_url") and s["verification"]["status"].startswith("aprovada")]
    def fetch(s):
        if a.fixtures: return open(os.path.join(a.fixtures, s["id"] + ".xml"), "rb").read()
        req = urllib.request.Request(s["feed_url"], headers={"User-Agent": "RADAR-pessoal/0.1"})
        return urllib.request.urlopen(req, timeout=20).read()
    items, runs = run(src, fetch, a.date)
    lib.atomic_write(f"data/raw/{a.date}/rss-{lib.now_utc().strftime('%H%M')}.json", {"items": items})
    prev = lib.read_json("state/runs.json", {"runs": []}); prev["runs"].append({"at": lib.iso(lib.now_utc()), "sources": runs}); prev["runs"] = prev["runs"][-200:]
    lib.atomic_write("state/runs.json", prev); print(runs)

#!/usr/bin/env python3
"""Gera site/data.json (ou data.enc.json + archive/) e a página. O gate de horário é aplicado AQUI (CI/servidor): antes de publish_at o conteúdo nem entra nos arquivos.
Uso: build_site.py [--now ISO] [--inline saida.html] [--encrypt] [--shell]
  --shell   implantação inicial: NENHUM conteúdo real (nem cifrado), só a casca; serve para testar autenticação e URLs antes de liberar os dados."""
import argparse, base64, glob, json, os, secrets, shutil, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from radar import lib, reliability as rel
ap = argparse.ArgumentParser(); ap.add_argument("--now"); ap.add_argument("--inline"); ap.add_argument("--encrypt", action="store_true"); ap.add_argument("--shell", action="store_true"); a = ap.parse_args()
now = lib.parse_iso(a.now) if a.now else lib.now_utc()
# nada de sobras: um build que falhar não pode deixar conteúdo antigo/claro publicável
for f in ("site/data.json", "site/data.enc.json"):
    if os.path.exists(f): os.remove(f)
shutil.rmtree("site/archive", ignore_errors=True)
CATS = {k: v["name"] for k, v in lib.read_json("config/categories.json").items()}
def material(i):
    d = f"data/materials/{i}"
    return {"informe": lib.read_json(f"{d}/informe.json"), "entenda": open(f"{d}/entenda.md", encoding="utf-8").read(), "checagem": lib.read_json(f"{d}/checagem.json"), "avaliacao": rel.evaluate(d),
            "roteiros": [{"versao": os.path.basename(p)[8:-3], "texto": open(p, encoding="utf-8").read()} for p in sorted(glob.glob(f"{d}/roteiro.v*.md"), key=lambda p: int(os.path.basename(p)[9:-3]))]}
def versoes(d): return sorted(int(m.group(1)) for f in os.listdir(f"data/editions/{d}") if (m := __import__("re").match(r"edition\.v(\d+)\.json$", f)))
dates = sorted(os.path.basename(d) for d in glob.glob("data/editions/*")); editions, current, archives = [], None, {}
out = {"generated_at": lib.iso(now), "slogan": "Seu mundo, em perspectiva.", "editions": [], "current": None, "next_publish_at": None}
if a.shell:
    out["shell"] = True; dates = []
for d in dates:
    ver = lib.latest_version("data", d); ed = lib.read_json(lib.edition_path("data", d, ver)); ok, why = lib.publishable(ed, now, ed["publish_at"])
    editions.append({"date": d, "version": ver, "versions": versoes(d) if ok else [], "status": ed["status"] if ok else "aguardando", "visible": ok, "changelog": ed.get("changelog", []) if ok else []})
    if ok:
        current = ed; vs = {v: lib.read_json(lib.edition_path("data", d, v)) for v in versoes(d)}; mats = {}
        for e in vs.values():
            for it in e["items"]:
                if it["material_state"] == "completo" and it["id"] not in mats: mats[it["id"]] = material(it["id"])
        archives[d] = {"date": d, "versions": {str(v): e for v, e in vs.items()}, "materials": mats, "cats": CATS}
out["editions"] = editions
if current is None and dates:
    out["next_publish_at"] = lib.read_json(lib.edition_path("data", dates[-1], lib.latest_version("data", dates[-1])))["publish_at"]
if current:
    d = current["date"]; src = lib.read_json("config/sources.json")["sources"]; pub = lib.read_json("state/published.json", {}).get(d, {})
    primeiro = lib.parse_iso(pub["first_published_at"]) if pub.get("first_published_at") else now
    atraso = max(0, round((primeiro - lib.parse_iso(current["publish_at"])).total_seconds() / 60))
    out["current"] = {"edition": current, "materials": {it["id"]: archives[d]["materials"][it["id"]] for it in current["items"] if it["material_state"] == "completo" and it["id"] in archives[d]["materials"]}, "cats": CATS,
        "publicacao": {"previsto_para": current["publish_at"], "primeira_publicacao": lib.iso(primeiro), "atraso_min": atraso, "estado": "no_horario" if atraso <= 5 else "atrasada",
                       "aviso": "O GitHub Actions não garante pontualidade; o RADAR tenta publicar às 08h, com horários redundantes, e mostra aqui qualquer atraso."},
        "status": {"fila": lib.Queue("state/queue.json").counts(), "fontes": [{"nome": s["name"], "status": s["verification"]["status"], "como": s["verification"]["how"]} for s in src],
                   "testes": lib.read_json("state/test_report.json", {}), "execucoes_coletor": lib.read_json("state/runs.json", {"runs": []})["runs"][-3:], "descoberta": lib.read_json("state/source_discovery.json", {})}}
if a.shell: out["shell_msg"] = "Implantação inicial de teste: nenhum conteúdo real foi publicado. Use esta página para testar a autenticação e todas as URLs."
os.makedirs("site", exist_ok=True)
shutil.rmtree("site/archive", ignore_errors=True)
def limpar(*fs):
    for f in fs:
        if os.path.exists(f): os.remove(f)
if a.encrypt:
    # Plano B de proteção: conteúdo cifrado (AES-256-GCM, chave por PBKDF2-SHA256). Os arquivos públicos nunca contêm texto claro.
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives import hashes
    senha = os.environ.get("RADAR_PASSPHRASE", "")
    if len(senha) < 14: sys.exit("RADAR_PASSPHRASE ausente ou curta demais (mínimo 14 caracteres; prefira 5 palavras)")
    salt, it = secrets.token_bytes(16), 600_000
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=it).derive(senha.encode()); b64 = lambda b: base64.b64encode(b).decode()
    def sela(obj):
        iv = secrets.token_bytes(12); return iv, AESGCM(key).encrypt(iv, json.dumps(obj, ensure_ascii=False).encode(), b"radar-v1")
    iv, ct = sela(out); lib.atomic_write("site/data.enc.json", {"v": 2, "kdf": "PBKDF2-SHA256", "iter": it, "salt": b64(salt), "iv": b64(iv), "ct": b64(ct), "archive": sorted(archives)})
    for dd, arq in archives.items(): iv2, ct2 = sela(arq); lib.atomic_write(f"site/archive/{dd}.enc.json", {"iv": b64(iv2), "ct": b64(ct2)})
    limpar("site/data.json")
else:
    lib.atomic_write("site/data.json", dict(out, archive=sorted(archives)))
    for dd, arq in archives.items(): lib.atomic_write(f"site/archive/{dd}.json", arq)
    limpar("site/data.enc.json")
html = open("site/template.html", encoding="utf-8").read()
open("site/index.html", "w", encoding="utf-8").write(html)
if a.inline: open(a.inline, "w", encoding="utf-8").write(html.replace("window.__DATA__ = null;", "window.__DATA__ = " + json.dumps(dict(out, archive=sorted(archives), archive_inline=archives), ensure_ascii=False).replace("</", "<\\/") + ";"))
open("site/_headers", "w").write("/*\n  X-Robots-Tag: noindex, nofollow\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: no-referrer\n  Cache-Control: no-store\n  Content-Security-Policy: default-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; script-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'\n")
open("site/robots.txt", "w").write("User-agent: *\nDisallow: /\n")
print("shell (sem conteúdo)" if a.shell else "visível" if current else "aguardando publicação", "-", len(json.dumps(out)), "bytes", "-", len(archives), "arquivo(s) de histórico")

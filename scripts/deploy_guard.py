#!/usr/bin/env python3
"""Decide o MODO de publicação. Nunca publica em texto claro por falha ou ausência de configuração.
Modos: shell (sem conteúdo real, sem cifra) | shell-encrypted (casca cifrada, para testar a senha) | encrypted (conteúdo cifrado) | plain (conteúdo; só com Cloudflare Access comprovado)
Entradas (ambiente): RADAR_PROTECAO_VALIDADA, RADAR_PROTECAO_TIPO (senha|access), RADAR_PASSPHRASE, RADAR_URL (para sondagem anônima do Access).
Saída: linha 'modo=...' em $GITHUB_OUTPUT e no stdout."""
import json, os, sys, urllib.error, urllib.request
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
def status_anonimo(url, timeout=15):
    try: return urllib.request.build_opener(_NoRedirect).open(urllib.request.Request(url, headers={"User-Agent": "RADAR-guard/1"}), timeout=timeout).status
    except urllib.error.HTTPError as e: return e.code
    except Exception: return None
def protegido_por_access(base, sonda=status_anonimo):
    """Sondagem anônima: a página inicial e os arquivos de dados precisam responder redirecionamento (login) ou 401/403."""
    base = base.rstrip("/"); res = {p: sonda(base + p) for p in ("/", "/data.json", "/data.enc.json", "/archive/2000-01-01.json")}
    return all(c in (301, 302, 303, 307, 308, 401, 403) for c in res.values()), res
def decidir(env, sonda=status_anonimo):
    validada = env.get("RADAR_PROTECAO_VALIDADA", "").strip().lower() == "true"; tipo = env.get("RADAR_PROTECAO_TIPO", "").strip().lower(); senha = env.get("RADAR_PASSPHRASE", "")
    senha_ok = len(senha) >= 14
    if not validada:
        return ("shell-encrypted" if senha_ok else "shell"), "proteção não validada: só a casca, sem conteúdo real"
    if tipo == "senha":
        return ("encrypted", "conteúdo cifrado com a senha") if senha_ok else ("shell", "RADAR_PASSPHRASE ausente/curta: nada de texto claro, só a casca")
    if tipo == "access":
        url = env.get("RADAR_URL", "")
        if not url: return "shell", "RADAR_URL ausente: não dá para comprovar o Access"
        ok, res = protegido_por_access(url, sonda)
        return ("plain", "Cloudflare Access comprovado por sondagem anônima") if ok else ("shell", f"Access NÃO comprovado ({res}): só a casca")
    return "shell", "RADAR_PROTECAO_TIPO ausente/inválido (use senha ou access): só a casca"
def ja_publicado(registro, date, version, modo): return registro.get(date, {}).get("deploys", {}).get(modo) == version
def duplicata(registro, editions_dir="data/editions"):
    """True se a edição mais recente já foi implantada COM CONTEÚDO nesta mesma versão (slots redundantes saem cedo e economizam minutos)."""
    import glob, re
    ds = sorted(os.path.basename(d) for d in glob.glob(f"{editions_dir}/*"))
    if not ds: return False
    vs = [int(m.group(1)) for f in os.listdir(f"{editions_dir}/{ds[-1]}") if (m := re.match(r"edition\.v(\d+)\.json$", f))]
    return bool(vs) and any(v == max(vs) for m, v in registro.get(ds[-1], {}).get("deploys", {}).items() if not m.startswith("shell"))
if __name__ == "__main__":
    if "--duplicata" in sys.argv:
        dup = duplicata(json.load(open("state/published.json")) if os.path.exists("state/published.json") else {}); print("skip=" + str(dup).lower())
        if os.environ.get("GITHUB_OUTPUT"): open(os.environ["GITHUB_OUTPUT"], "a").write(f"skip={str(dup).lower()}\n")
        sys.exit(0)
    modo, why = decidir(os.environ); print(f"modo={modo}\n# {why}")
    if os.environ.get("GITHUB_OUTPUT"): open(os.environ["GITHUB_OUTPUT"], "a").write(f"modo={modo}\n")
    if modo.startswith("shell") and os.environ.get("RADAR_PROTECAO_VALIDADA", "").lower() == "true": print("::warning::proteção declarada como validada, mas a configuração não permite publicar conteúdo; publicando só a casca")

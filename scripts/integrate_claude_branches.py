#!/usr/bin/env python3
"""Integra branches claude/* ao main de forma segura. DEVE rodar a partir de um checkout do MAIN confiável.
Nunca executa código vindo do branch: o branch é tratado como dados. Passos por branch:
 1) verifica a lista de alterações (radar/branchguard.py, do main);  2) copia SOMENTE os arquivos de conteúdo aprovados;
 3) mescla a fila semanticamente;  4) roda a validação e os testes do main sobre o resultado;  5) commit + push; branch apagado.
Qualquer falha reverte e deixa o branch intacto (exit 1 ao final, para o job ficar vermelho e você ser avisado)."""
import json, os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from radar import branchguard as g, lib
def git(*a, check=True, text=True): return subprocess.run(["git", *a], capture_output=True, text=text, check=check)
def existe(rev, p): return subprocess.run(["git", "cat-file", "-e", f"{rev}:{p}"], capture_output=True).returncode == 0
def mostrar(rev, p): return git("show", f"{rev}:{p}").stdout
CMDS = (["scripts/validate_materials.py"], ["scripts/run_tests.py", "--sem-navegador"])
def integrar(branch, main="HEAD", validar=True, push=True, remoto="origin", cmds=CMDS):
    head0 = git("rev-parse", "HEAD").stdout.strip(); mb = git("merge-base", main, branch).stdout.strip()
    mud = g.parse_raw(git("diff", "--raw", "-z", "--no-renames", mb, branch).stdout)
    if not mud: return "vazio"
    erros = g.verificar(mud, lambda p: existe(main, p))
    if erros: return "reprovado: " + "; ".join(erros)
    # a árvore de trabalho precisa estar limpa para poder reverter com segurança
    if git("status", "--porcelain").stdout.strip(): return "reprovado: árvore de trabalho suja"
    for _, st, p, *_ in mud:
        if p == "state/queue.json":
            base = json.loads(mostrar(mb, p)) if existe(mb, p) else {"items": {}}; mainq = json.loads(open(p, encoding="utf-8").read()) if os.path.exists(p) else {"items": {}}
            lib.atomic_write(p, lib.merge_queue(base, mainq, json.loads(mostrar(branch, p))))
        elif p in ("state/ai_runs.json", "state/consumo.json"):
            b = json.loads(mostrar(mb, p)) if existe(mb, p) else None; m = json.loads(open(p, encoding="utf-8").read()) if os.path.exists(p) else None; r = json.loads(mostrar(branch, p))
            if m != b and m is not None and isinstance(r.get("runs"), list) and isinstance(m.get("runs"), list):  # ambos mudaram: união dos registros
                r["runs"] = m["runs"] + [x for x in r["runs"] if x not in m["runs"]]
            elif m != b and m is not None: git("reset", "-q", "--hard", head0); return f"reprovado: conflito em {p}"
            lib.atomic_write(p, r)
        else:
            os.makedirs(os.path.dirname(p) or ".", exist_ok=True); open(p, "w", encoding="utf-8").write(mostrar(branch, p))
    try:
        if validar:
            for cmd in cmds:
                r = subprocess.run([sys.executable, *cmd], capture_output=True, text=True)
                if r.returncode: raise RuntimeError(f"{cmd[0]} falhou: " + (r.stdout + r.stderr)[-400:])
        git("add", "-A", "data", "state")
        # os relatórios de teste/browser regenerados pela validação não fazem parte do lote
        git("reset", "-q", "--", "state/test_report.json", "state/browser_report.json", check=False)
        if git("diff", "--cached", "--quiet", check=False).returncode == 0: git("checkout", "--", "."); return "vazio"
        git("-c", "user.name=radar-bot", "-c", "user.email=radar-bot@users.noreply.github.com", "commit", "-q", "-m", f"lote de IA validado: {branch}")
        if push: git("push", remoto, "HEAD:main"); git("push", remoto, "--delete", branch.replace(f"{remoto}/", "", 1), check=False)
        return "integrado"
    except Exception as e:
        git("reset", "-q", "--hard", head0); git("clean", "-fdq", "data", "state"); return f"reprovado: {e}"
def main():
    git("fetch", "origin", "+refs/heads/*:refs/remotes/origin/*", check=False)
    brs = [b.strip() for b in git("for-each-ref", "--format=%(refname:short)", "refs/remotes/origin/claude/").stdout.split() if b.strip()]
    bad = 0
    for b in brs:
        git("reset", "-q", "--hard", "origin/main"); git("clean", "-fdq", "data", "state")
        r = integrar(b); print(f"{b}: {r}")
        if r.startswith("reprovado"): bad += 1
    sys.exit(1 if bad else 0)
if __name__ == "__main__": main()

#!/usr/bin/env python3
"""Verifica um branch contra o main (usa radar/branchguard.py). Uso: check_branch_paths.py BASE [BRANCH]  (padrão HEAD)"""
import os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from radar import branchguard as g
base = sys.argv[1] if len(sys.argv) > 1 else "origin/main"; br = sys.argv[2] if len(sys.argv) > 2 else "HEAD"
mb = subprocess.run(["git", "merge-base", base, br], capture_output=True, text=True, check=True).stdout.strip()
out = subprocess.run(["git", "diff", "--raw", "-z", "--no-renames", mb, br], capture_output=True, text=True, check=True).stdout
existe = lambda p: subprocess.run(["git", "cat-file", "-e", f"{base}:{p}"], capture_output=True).returncode == 0
erros = g.verificar(g.parse_raw(out), existe)
if erros: print("REPROVADO:", *erros, sep="\n  "); sys.exit(1)
print("ok: somente arquivos de conteúdo")

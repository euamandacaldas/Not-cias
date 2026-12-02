#!/usr/bin/env python3
"""Estima minutos/mês de GitHub Actions a partir dos crons dos workflows (config/custos.json). Uso: estimate_actions_cost.py [--json]"""
import glob, json, os, re, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
def execucoes_por_dia(cron):
    m, h, *_ = cron.split()
    def n(f, hi): return hi if f == "*" else (hi // int(f[2:]) if f.startswith("*/") else len(f.split(",")))
    return n(h, 24) * n(m, 60) if not m.startswith("*/") else 24 * (60 // int(m[2:]))
def estimar(root=ROOT):
    c = json.load(open(os.path.join(root, "config/custos.json"))); por = c["minutos_por_execucao"]; tot = {}
    for f in sorted(glob.glob(os.path.join(root, ".github/workflows/*.yml"))):
        nome = os.path.basename(f)[:-4]; t = open(f, encoding="utf-8").read(); crons = re.findall(r'cron:\s*"([^"]+)"', t); dia = 0.0
        for cr in crons:
            semanal = cr.split()[4] != "*"; dia += execucoes_por_dia(cr) * (1 / 7 if semanal else 1)
        if nome == "publish":
            tot[nome] = dia / 3 * por["publish"] * 30 + dia * por["publish-check"] * 30 - dia / 3 * por["publish-check"] * 30  # 1 execução cheia por dia + checks
        else: tot[nome] = dia * por.get(nome, 2) * 30
    return {"por_workflow_min_mes": {k: round(v) for k, v in tot.items()}, "total_min_mes": round(sum(tot.values())), "franquia": c["franquia_minutos_mes"], "limite_alvo": round(c["franquia_minutos_mes"] * c["margem_alvo"])}
if __name__ == "__main__":
    r = estimar(); print(json.dumps(r, ensure_ascii=False, indent=1)); sys.exit(0 if r["total_min_mes"] <= r["limite_alvo"] else 1)

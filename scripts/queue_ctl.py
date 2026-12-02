#!/usr/bin/env python3
"""Controle da fila para os lotes de IA (usar SEMPRE em vez de editar state/queue.json à mão).
  claim --stage informe|entenda_explique|checagem [--n N] [--now ISO]   -> imprime ids reivindicados
  advance ID PROXIMA_ETAPA                                                -> mesmo item segue para o próximo lote (exige os arquivos da etapa)
  finish ID                                                               -> só na etapa checagem: concluido se apto, senão bloqueado
  fail ID "erro"  |  status"""
import argparse, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from radar import lib, reliability as rel
ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("args", nargs="*"); ap.add_argument("--stage"); ap.add_argument("--n", type=int); ap.add_argument("--now"); ap.add_argument("--queue", default="state/queue.json"); ap.add_argument("--root", default="data/materials"); a = ap.parse_args()
now = lib.parse_iso(a.now) if a.now else lib.now_utc(); cfg = lib.read_json("config/weights.json")
q = lib.Queue(a.queue, cfg["lease_s"], cfg["max_attempts"])
def exigir(k, to):
    d = f"{a.root}/{k}"
    need = {"entenda_explique": ["informe.json", "checagem.json"], "checagem": ["entenda.md"]}[to]
    miss = [f for f in need if not os.path.exists(f"{d}/{f}")]
    if to == "checagem" and not rel.latest_roteiro(d)[0]: miss.append("roteiro.vN.md")
    if to == "entenda_explique":
        e = lib.validate(lib.read_json(f"{d}/informe.json"), lib.load_schema("informe")) if not miss else ["ausente"]
        if e: miss += e
    if miss: sys.exit(f"{k}: não pode avançar para {to}; faltam/erros: {miss}")
if a.cmd == "claim":
    if a.stage not in lib.STAGES: sys.exit("use --stage " + "|".join(lib.STAGES))
    print(*q.claim(a.n or cfg.get("batch_limit", 5), now, a.stage), sep="\n")
elif a.cmd == "advance": k, to = a.args; exigir(k, to); q.advance(k, to, now); print(k, "->", to)
elif a.cmd == "finish":
    k = a.args[0]; ev = rel.evaluate(f"{a.root}/{k}"); apto = ev["gravacao"]["estado"] == "apto"
    q.finish(k, apto, ev["gravacao"]["motivos"]); print(k, "concluido" if apto else "bloqueado: " + "; ".join(ev["gravacao"]["motivos"])[:200])
elif a.cmd == "fail": q.fail(a.args[0], a.args[1] if len(a.args) > 1 else "erro"); print(a.args[0], q.d["items"][a.args[0]]["state"])
elif a.cmd == "status": print({k: (v["state"], v.get("stage")) for k, v in q.d["items"].items()})
else: sys.exit("comando desconhecido")

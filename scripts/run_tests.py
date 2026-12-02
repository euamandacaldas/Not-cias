#!/usr/bin/env python3
"""Roda os testes e grava state/test_report.json por categoria. Uso: run_tests.py [--sem-navegador]
Categorias: unitario, simulacao (pipeline/gate com dados locais), navegador (Chrome real), producao (nunca executado aqui)."""
import json, os, shutil, subprocess, sys, time, unittest
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT); os.chdir(ROOT)
from radar import lib
SIM = ("test_pipeline", "test_discovery", "test_security", "test_correcoes")
class R(unittest.TextTestResult):
    log = []
    def _a(s, t, r, e=None):
        d = {"teste": t.id().split(".", 2)[-1], "arquivo": t.id().split(".")[0] if not t.id().startswith("tests.") else t.id().split(".")[1], "resultado": r}
        if e: d["erro"] = str(e[1])[:200]
        R.log.append(d)
    def addSuccess(s, t): super().addSuccess(t); s._a(t, "ok")
    def addFailure(s, t, e): super().addFailure(t, e); s._a(t, "falhou", e)
    def addError(s, t, e): super().addError(t, e); s._a(t, "erro", e)
t0 = time.time()
res = unittest.TextTestRunner(resultclass=R, verbosity=0, stream=open(os.devnull, "w")).run(unittest.defaultTestLoader.discover("tests", "test_*.py"))
uni = [c for c in R.log if c["arquivo"] not in SIM]; sim = [c for c in R.log if c["arquivo"] in SIM]
ok = lambda l: sum(c["resultado"] == "ok" for c in l)
cats = [{"tipo": "unitario", "resultado": f"{ok(uni)}/{len(uni)}", "nota": "Regras de dados, validação, confiabilidade e portão de gravação."},
        {"tipo": "simulacao", "resultado": f"{ok(sim)}/{len(sim)}", "nota": "Pipeline, fila, recuperação, descoberta de fontes (servidor local), segurança e portão de horário com relógio simulado."}]
total, okt = res.testsRun, ok(R.log); falha = not res.wasSuccessful()
if "--sem-navegador" not in sys.argv and shutil.which("google-chrome"):
    r = subprocess.run([sys.executable, "tests/browser_test.py"], capture_output=True, text=True)
    try: b = json.load(open("state/browser_report.json", encoding="utf-8")); cats.append({"tipo": "navegador", "resultado": f"{b.get('ok')}/{b.get('total')}", "nota": "Chrome real: botões, teleprompter, responsivo, contraste, ausência de verde, portal cifrado."}); total += b.get("total", 0); okt += b.get("ok", 0); falha = falha or r.returncode != 0
    except Exception as e: cats.append({"tipo": "navegador", "resultado": "erro", "nota": str(e)}); falha = True
else: cats.append({"tipo": "navegador", "resultado": "não executado nesta rodada", "nota": "Rode sem --sem-navegador onde houver Chrome e Playwright."})
cats.append({"tipo": "producao", "resultado": "não executado", "nota": "GitHub Actions, Cloudflare, tarefas agendadas, publicação das 08h e consumo da franquia só podem ser verificados após a implantação."})
rep = {"executado_em": lib.iso(lib.now_utc()), "ambiente": "sessão de desenvolvimento do Claude (sem acesso a GitHub, Actions ou fontes externas)" if not os.environ.get("GITHUB_ACTIONS") else "GitHub Actions", "total": total, "ok": okt, "duracao_s": round(time.time() - t0, 3), "categorias": cats, "casos": R.log}
lib.atomic_write("state/test_report.json", rep); print(okt, "/", total, "testes ok"); sys.exit(1 if falha else 0)

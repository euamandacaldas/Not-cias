import json, os, shutil, subprocess, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
from radar import lib
def run(cwd, *a): return subprocess.run([sys.executable, *a], cwd=cwd, capture_output=True, text=True)
class Pipeline(unittest.TestCase):
    def setUp(self):
        self.d = os.path.join(tempfile.mkdtemp(), "r"); shutil.copytree(ROOT, self.d, ignore=shutil.ignore_patterns("__pycache__", ".git", "dist"))
        os.remove(os.path.join(self.d, "state/queue.json")) if os.path.exists(os.path.join(self.d, "state/queue.json")) else None
    def test_reexecucao_do_pipeline_nao_duplica_a_fila(self):
        a = run(self.d, "scripts/run_pipeline.py", "2026-12-01", "2026-12-01T23:40:00Z"); self.assertEqual(a.returncode, 0, a.stderr)
        n1 = lib.read_json(f"{self.d}/state/queue.json")["items"]; b = run(self.d, "scripts/run_pipeline.py", "2026-12-01", "2026-12-01T23:40:00Z"); self.assertEqual(b.returncode, 0, b.stderr)
        n2 = lib.read_json(f"{self.d}/state/queue.json")["items"]; self.assertEqual(set(n1), set(n2)); self.assertGreaterEqual(len(n1), 3)
    def test_interrupcao_com_lease_expirado_retoma_sem_perder_item(self):
        run(self.d, "scripts/run_pipeline.py", "2026-12-01", "2026-12-01T23:40:00Z")
        q = lib.Queue(f"{self.d}/state/queue.json", 1800, 3); t0 = lib.parse_iso("2026-12-02T01:00:00Z")
        ids = q.claim(2, t0); self.assertTrue(ids)
        q2 = lib.Queue(f"{self.d}/state/queue.json", 1800, 3)   # processo "morreu": novo processo relê o estado
        self.assertFalse(set(q2.claim(5, lib.parse_iso("2026-12-02T01:10:00Z"))) & set(ids))  # lease ainda vale
        c3 = q2.claim(5, lib.parse_iso("2026-12-02T01:40:00Z")); self.assertTrue(set(ids) <= set(c3))  # lease expirou: retoma
    def test_item_invalido_e_isolado_sem_derrubar_o_lote(self):
        raw = lib.read_json(f"{self.d}/data/raw/2026-12-01/websearch-seed.json"); raw["items"].append({"title": "sem url"}); lib.atomic_write(f"{self.d}/data/raw/2026-12-01/websearch-seed.json", raw)
        r = run(self.d, "scripts/run_pipeline.py", "2026-12-01", "2026-12-01T23:40:00Z"); self.assertEqual(r.returncode, 0, r.stderr); self.assertIn('"invalidos": 1', r.stdout)
    def test_recuperacao_apos_arquivo_de_estado_corrompido(self):
        p = f"{self.d}/state/queue.json"
        if not os.path.exists(p): run(self.d, "scripts/run_pipeline.py", "2026-12-01", "2026-12-01T23:40:00Z")
        open(p, "w").write("{corrompido")
        r = run(self.d, "scripts/restore_state.py"); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(isinstance(lib.read_json(p)["items"], dict))
if __name__ == "__main__": unittest.main()

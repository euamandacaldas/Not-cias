import functools, http.server, json, os, sys, tempfile, threading, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from radar import lib
import discover_sources as ds
NOW = lib.parse_iso("2026-12-01T12:00:00Z")
RSS_OK = b'<rss><channel><item><title>Teste</title><link>https://x.org/1</link><pubDate>Mon, 30 Nov 2026 10:00:00 +0000</pubDate></item></channel></rss>'
RSS_OLD = b'<rss><channel><item><title>Velho</title><link>https://x.org/2</link><pubDate>Mon, 01 Jan 2024 10:00:00 +0000</pubDate></item></channel></rss>'
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        r = {"/ok.xml": (200, RSS_OK), "/velho.xml": (200, RSS_OLD), "/html": (200, b"<html>nao e feed</html>"), "/vazio.xml": (200, b"<rss><channel></channel></rss>"), "/quebrado.xml": (200, b"<rss><item>")}
        if self.path == "/home": c, b = 200, b'<html><head><link rel="alternate" type="application/rss+xml" href="/ok.xml"></head></html>'
        elif self.path == "/home-sem": c, b = 200, b"<html><head></head></html>"
        else: c, b = r.get(self.path, (404, b"nao"))
        self.send_response(c); self.end_headers(); self.wfile.write(b)
class Descoberta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=cls.srv.serve_forever, daemon=True).start(); cls.b = f"http://127.0.0.1:{cls.srv.server_address[1]}"
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown()
    def c(self, hints, home="/home-sem"): return {"id": "t", "name": "T", "category": "ia", "homepage": self.b + home, "feed_hints": [self.b + h for h in hints], "reliability": "alta"}
    def test_feed_valido_vira_operacional_com_metricas(self):
        r = ds.descobrir(self.c(["/ok.xml"]), NOW, 45); self.assertEqual(r["status"], "operacional"); self.assertEqual(r["formato"], "rss"); self.assertIsNotNone(r["ms"]); self.assertEqual(r["tentativas"][0]["http"], 200)
    def test_palpite_404_permanece_candidata_com_erro_registrado(self):
        r = ds.descobrir(self.c(["/nao-existe.xml"]), NOW, 45); self.assertEqual(r["status"], "candidata"); self.assertEqual(r["tentativas"][0]["http"], 404); self.assertIn("404", r["motivo"] or "")
    def test_html_no_lugar_de_feed_e_rejeitado(self):
        self.assertEqual(ds.descobrir(self.c(["/html"]), NOW, 45)["status"], "candidata")
    def test_feed_vazio_ou_quebrado_ou_velho_e_rejeitado(self):
        for h in ("/vazio.xml", "/quebrado.xml", "/velho.xml"): self.assertEqual(ds.descobrir(self.c([h]), NOW, 45)["status"], "candidata", h)
    def test_autodescoberta_pela_pagina_inicial(self):
        r = ds.descobrir(self.c([], "/home"), NOW, 45); self.assertEqual(r["status"], "operacional"); self.assertEqual(r["tentativas"][0]["origem"], "autodescoberta")
    def test_servidor_fora_do_ar_nao_derruba_a_execucao(self):
        c = {"id": "x", "name": "X", "category": "ia", "homepage": "http://127.0.0.1:1/", "feed_hints": ["http://127.0.0.1:1/f.xml"], "reliability": "alta"}
        r = ds.descobrir(c, NOW, 45); self.assertEqual(r["status"], "candidata"); self.assertTrue(r["tentativas"][0]["erro"])
    def test_catalogo_de_candidatas_cobre_as_dez_categorias_com_2_ou_mais(self):
        cs = lib.read_json("config/source_candidates.json")["candidates"]; cats = lib.read_json("config/categories.json")
        for k in cats: self.assertGreaterEqual(sum(c["category"] == k for c in cs), 2, k)
        for c in cs: self.assertTrue(c["homepage"].startswith("https://"))
if __name__ == "__main__": unittest.main()

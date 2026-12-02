import os, sys, tempfile, unittest, shutil, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from radar import lib
import collect
NOW = lib.parse_iso("2026-12-01T23:40:00Z")
RSS = """<rss><channel><item><title>Titulo bom de teste</title><link>http://exemplo.org/a?utm_source=x</link><pubDate>Tue, 01 Dec 2026 10:00:00 +0000</pubDate><description>resumo</description></item>
<item><title>Data quebrada</title><link>https://exemplo.org/b</link><pubDate>ontem de manhã</pubDate></item></channel></rss>""".encode()
ATOM = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Entrada atom</title><link href="https://atom.org/e1"/><updated>2026-12-01T09:00:00Z</updated><summary>s</summary></entry></feed>""".encode()
SRC = lambda i: {"id": i, "category": "ia", "reliability": "alta"}

def I(t, u, **k): return dict(title=t, url=u, category="ia", excerpt=k.pop("excerpt", ""), source_id="s", **k)

class Dedupe(unittest.TestCase):
    def test_four_levels(self):
        a = I("Anthropic adia modelo seguinte por seis semanas", "https://a.com/x?utm_source=1")
        b = I("outro titulo", "https://www.a.com/x/")                       # nível 1: URL canônica
        c = I("Anthropic adia modelo seguinte por seis semanas", "https://b.com/y")  # nível 2/3: mesmo título
        d = I("Anthropic adia o modelo seguinte por seis semanas", "https://c.com/z")  # nível 3: similar
        e = I("Amodei pede leis para frear a fronteira da IA", "https://d.com/w", event_hint="anthropic adia modelo seguinte seis semanas")  # nível 4: mesmo acontecimento, NÃO descartado
        kept, dups, ev = lib.dedupe([a, b, c, d, e])
        self.assertEqual({x["level"] for x in dups}, {1, 2, 3}); self.assertEqual(len(kept), 2)
        self.assertEqual(kept[0]["event_id"], kept[1]["event_id"]); self.assertEqual(len(ev), 1)
    def test_followup_is_not_duplicate(self):
        a = I("Senado aprova fim da escala 6x1", "https://a.com/1"); b = I("Fim da escala 6x1 é promulgado pelo Congresso", "https://a.com/2")
        kept, dups, _ = lib.dedupe([a, b]); self.assertEqual((len(kept), len(dups)), (2, 0))

class Collector(unittest.TestCase):
    def test_source_failure_isolated(self):
        feeds = {"ok": RSS, "atom": ATOM, "quebrada": b"<rss><item>"}
        def fetch(s):
            if s["id"] == "fora": raise TimeoutError("sem rede")
            return feeds[s["id"]]
        items, runs = collect.run([SRC("ok"), SRC("atom"), SRC("quebrada"), SRC("fora")], fetch, "2026-12-01")
        st = {r["source"]: r["ok"] for r in runs}
        self.assertEqual(st, {"ok": True, "atom": True, "quebrada": False, "fora": False}); self.assertEqual(len(items), 3)
        self.assertTrue(items[0]["url"].startswith("https://")); self.assertIsNone(items[1]["published_at"])  # data inválida não é inventada
        schema = lib.load_schema("raw_item", os.path.join(os.path.dirname(__file__), "..", "schemas"))
        self.assertEqual(lib.validate({k: v for k, v in items[0].items() if k != "category"}, schema), [])

class Schema(unittest.TestCase):
    def test_rejects_bad(self):
        s = lib.load_schema("raw_item", os.path.join(os.path.dirname(__file__), "..", "schemas"))
        self.assertTrue(lib.validate({"id": "xx", "title": "a", "url": "http://x"}, s))

class Fresh(unittest.TestCase):
    def test_gate(self):
        old = {"published_at": "2026-10-14T12:00:00Z"}
        self.assertFalse(lib.is_fresh(old, NOW)[0])
        self.assertTrue(lib.is_fresh(dict(old, followup_of="x"), NOW)[0])
        self.assertTrue(lib.is_fresh(dict(old, upcoming_event_at="2026-12-09T21:30:00Z"), NOW)[0])
        self.assertFalse(lib.is_fresh({}, NOW)[0])
        self.assertTrue(lib.is_fresh({"published_at": "2026-12-01T10:00:00Z"}, NOW)[0])
    def test_invalid_source_zero(self):
        s, _ = lib.score({"title": "x"}, [], lib.read_json("config/weights.json"), source_ok=False, now=NOW); self.assertEqual(s, 0)

class QueueT(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(); self.p = os.path.join(self.d, "q.json")
    def tearDown(self): shutil.rmtree(self.d)
    def test_interrupt_resume_no_dup(self):
        q = lib.Queue(self.p, lease_s=600)
        for i, pr in enumerate([90, 80, 70, 60, 50]): q.enqueue(f"i{i}", pr)
        self.assertFalse(q.enqueue("i0", 99))                       # idempotente
        got = q.claim(2, NOW); self.assertEqual(got, ["i0", "i1"]); q.complete("i0")
        # processo morre aqui: i1 ficou 'processando'. Nova instância lê o disco.
        q2 = lib.Queue(self.p, lease_s=600)
        self.assertEqual(q2.claim(3, NOW + dt.timedelta(seconds=10)), ["i2", "i3", "i4"])   # trava ainda válida: i1 não é pego
        nxt = q2.claim(5, NOW + dt.timedelta(seconds=700))                                   # trava vencida: i1 volta
        self.assertIn("i1", nxt); self.assertNotIn("i0", nxt)                                # concluído nunca reprocessa
        self.assertEqual(q2.d["items"]["i0"]["state"], "concluido")
    def test_retries_then_fail(self):
        q = lib.Queue(self.p, max_attempts=3); q.enqueue("x", 1)
        for n in range(3): q.claim(1, NOW); q.fail("x", "erro de fonte")
        self.assertEqual(q.d["items"]["x"]["state"], "falhou"); self.assertEqual(q.claim(1, NOW), [])

class Editions(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp()
    def tearDown(self): shutil.rmtree(self.d)
    def ed(self, st="completa"): return {"date": "2026-12-02", "version": 1, "status": st, "generated_at": "x", "publish_at": "2026-12-02T11:00:00Z", "items": [], "counts": {}}
    def test_immutable_and_correction(self):
        lib.save_edition(self.d, self.ed())
        with self.assertRaises(FileExistsError): lib.save_edition(self.d, self.ed())
        n = lib.correct_edition(self.d, "2026-12-02", lambda e: e.update(status="parcial"), "erro de data", NOW)
        self.assertEqual((n["version"], lib.latest_version(self.d, "2026-12-02")), (2, 2))
        self.assertEqual(lib.read_json(lib.edition_path(self.d, "2026-12-02", 1))["status"], "completa")  # v1 preservada
        self.assertEqual(n["changelog"][0]["reason"], "erro de data")
    def test_publish_gate(self):
        e = self.ed("parcial")
        self.assertFalse(lib.publishable(e, lib.parse_iso("2026-12-02T10:59:59Z"), e["publish_at"])[0])   # 07h59 BRT
        ok, why = lib.publishable(e, lib.parse_iso("2026-12-02T11:00:00Z"), e["publish_at"])            # 08h00 BRT
        self.assertTrue(ok); self.assertIn("parcial", why)

class Injection(unittest.TestCase):
    def test_unknown_links_flagged(self):
        txt = "Veja https://senado.leg.br/a e também https://malicioso.example/x?ref=1"
        self.assertEqual(lib.unknown_urls(txt, ["https://www.senado.leg.br/a"]), ["https://malicioso.example/x?ref=1"])

if __name__ == "__main__": unittest.main(verbosity=2)

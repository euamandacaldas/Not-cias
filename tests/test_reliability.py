import copy, glob, json, os, re, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from radar import lib, reliability as rel
NOW = lib.parse_iso("2026-12-02T00:00:00Z")
MATS = sorted(glob.glob("data/materials/*"))

def clone(d):
    t = tempfile.mkdtemp(); dst = os.path.join(t, os.path.basename(d)); shutil.copytree(d, dst); return dst

class Estagios(unittest.TestCase):
    def test_materiais_reais_passam_nas_etapas(self):
        self.assertEqual(len(MATS), 3)
        for d in MATS:
            ev = rel.evaluate(d)
            for k in ("estrutural", "fontes", "editorial"): self.assertTrue(ev[k]["ok"], (d, k, ev[k]["erros"]))
            if d.endswith("cf62259d2b70f8d1"):  # 6x1: legislação; só resumo de ferramenta -> bloqueado até leitura direta (config/reliability.json)
                self.assertEqual(ev["gravacao"]["estado"], "bloqueado"); self.assertEqual(ev["verificacao_factual"]["estado"], "pendente_acesso_direto")
            else:
                self.assertTrue(ev["factual"]["ok"], ev["factual"]["erros"]); self.assertEqual(ev["gravacao"]["estado"], "apto", ev["gravacao"]["motivos"])
    def test_cada_afirmacao_essencial_tem_evidencia_e_fonte_existente(self):
        for d in MATS:
            chk = lib.read_json(f"{d}/checagem.json"); ids = {s["id"] for s in chk["sources"]}
            for c in chk["claims"]:
                for e in c["evidence"]: self.assertIn(e["source_id"], ids)
                if c["essential"]: self.assertTrue(c["evidence"], c["id"])

class Bloqueio(unittest.TestCase):
    def setUp(self): self.d = clone(MATS[0]); self.chk = lib.read_json(f"{self.d}/checagem.json")
    def save(self): lib.atomic_write(f"{self.d}/checagem.json", self.chk)
    def test_afirmacao_essencial_sem_evidencia_bloqueia(self):
        c = next(c for c in self.chk["claims"] if c["essential"]); c["evidence"] = []; self.save()
        ev = rel.evaluate(self.d); self.assertEqual(ev["gravacao"]["estado"], "bloqueado"); self.assertFalse(ev["fontes"]["ok"] and ev["factual"]["ok"])
    def test_status_digitado_a_mao_e_rejeitado(self):
        c = next(c for c in self.chk["claims"] if c["essential"]); c["evidence"] = [e for e in c["evidence"] if e["source_id"] != "es"][:1]
        c["evidence"][0]["source_id"] = next(s["id"] for s in self.chk["sources"] if s["acesso"] == "so_snippet"); c["status"] = "confirmada_primaria"; self.save()
        ev = rel.evaluate(self.d); self.assertFalse(ev["factual"]["ok"]); self.assertTrue(any("difere do calculado" in e for e in ev["factual"]["erros"]))
    def test_evidencia_contraditoria_gera_divergencia_e_bloqueia(self):
        c = next(c for c in self.chk["claims"] if c["essential"])
        src = next(s["id"] for s in self.chk["sources"] if s["tipo"] == "secundaria"); c["evidence"] = [{"source_id": src, "support": "apoia", "how": "x"}]
        pri = next(s for s in self.chk["sources"] if s["tipo"] == "primaria"); c["evidence"].append({"source_id": pri["id"], "support": "contradiz", "how": "x"}); c["status"] = "divergente"; self.save()
        ev = rel.evaluate(self.d); self.assertEqual(ev["factual"]["estados"][c["id"]], "divergente"); self.assertEqual(ev["gravacao"]["estado"], "bloqueado")
    def test_fonte_nao_acessada_nao_sustenta(self):
        for s in self.chk["sources"]: s["acesso"] = "nao_acessada"
        for c in self.chk["claims"]: c["status"] = rel.claim_state(c, {s["id"]: s for s in self.chk["sources"]})
        self.save(); ev = rel.evaluate(self.d); self.assertEqual(ev["gravacao"]["estado"], "bloqueado")
    def test_dois_secundarios_sem_origem_independente_nao_corroboram(self):
        srcs = {"a": {"tipo": "secundaria", "acesso": "resumo_ferramenta", "origem": "ap"}, "b": {"tipo": "secundaria", "acesso": "resumo_ferramenta", "origem": "ap"}}
        claim = {"label": "fato", "evidence": [{"source_id": "a", "support": "apoia"}, {"source_id": "b", "support": "apoia"}]}
        self.assertEqual(rel.claim_state(claim, srcs), "nao_confirmada")
        srcs["b"]["origem"] = "reuters"; self.assertEqual(rel.claim_state(claim, srcs), "corroborada")
    def test_divergencia_so_se_resolve_com_fonte_primaria(self):
        srcs = {"p": {"tipo": "primaria", "acesso": "resumo_ferramenta", "origem": "gov"}, "s": {"tipo": "secundaria", "acesso": "parcial", "origem": "x"}, "t": {"tipo": "secundaria", "acesso": "parcial", "origem": "y"}}
        claim = {"label": "fato", "evidence": [{"source_id": "s", "support": "apoia"}, {"source_id": "t", "support": "contradiz"}]}
        self.assertEqual(rel.claim_state(claim, srcs), "divergente")
        claim["evidence"].append({"source_id": "p", "support": "apoia"}); self.assertEqual(rel.claim_state(claim, srcs), "confirmada_primaria")
    def test_opiniao_nao_vira_fato(self):
        self.assertEqual(rel.claim_state({"label": "opiniao", "evidence": []}, {}), "nao_aplicavel")
    def test_aviso_de_conflito_obrigatorio_no_roteiro(self):
        p = f"{self.d}/roteiro.v2.md"; t = open(p, encoding="utf-8").read().replace("[AVISO DE TRANSPARÊNCIA]", "[OUTRO]"); open(p, "w", encoding="utf-8").write(t)
        self.assertTrue(any("aviso de conflito" in e for e in rel.evaluate(self.d)["editorial"]["erros"]))
    def test_checagem_dentro_do_roteiro_e_bloqueada(self):
        p = f"{self.d}/roteiro.v2.md"; open(p, "a", encoding="utf-8").write("\nConferência factual: tudo certo.\n")
        self.assertEqual(rel.evaluate(self.d)["gravacao"]["estado"], "bloqueado")
    def test_link_fora_das_fontes_e_bloqueado(self):
        p = f"{self.d}/entenda.md"; open(p, "a", encoding="utf-8").write("\nVeja https://site-inventado.example/x\n")
        self.assertFalse(rel.evaluate(self.d)["fontes"]["ok"])
    def test_roteiro_novo_exige_revalidacao(self):
        shutil.copy(f"{self.d}/roteiro.v2.md", f"{self.d}/roteiro.v3.md")
        ev = rel.evaluate(self.d); self.assertEqual(ev["gravacao"]["estado"], "bloqueado"); self.assertTrue(any("revalidação pendente" in m for m in ev["gravacao"]["motivos"]))
        ev = rel.revalidate(self.d, NOW, "teste"); self.assertEqual(ev["gravacao"]["estado"], "apto")
        self.assertEqual(lib.read_json(f"{self.d}/checagem.json")["history"][-1]["event"], "teste")
    def test_limiar_de_acesso_configuravel(self):
        old = rel.MIN_PRIMARY
        try:
            rel.MIN_PRIMARY = rel.ACESSO["integral"]; ev = rel.evaluate(MATS[0]); self.assertEqual(ev["gravacao"]["estado"], "bloqueado")
        finally: rel.MIN_PRIMARY = old

class Imutabilidade(unittest.TestCase):
    def test_roteiro_existente_nao_e_sobrescrito(self):
        sys.path.insert(0, "scripts"); import matutil
        d = clone(MATS[0]); root = os.path.dirname(d); inf = lib.read_json(f"{d}/informe.json"); chk = lib.read_json(f"{d}/checagem.json")
        with self.assertRaises(FileExistsError): matutil.save(os.path.basename(d), inf, chk["sources"], chk["claims"], "x", "y", 2, NOW, root=root)
    def test_correcao_gera_nova_versao_com_historico(self):
        d = clone(MATS[1]); n = len(lib.read_json(f"{d}/checagem.json")["history"])
        shutil.copy(f"{d}/roteiro.v2.md", f"{d}/roteiro.v3.md"); rel.revalidate(d, NOW, "correção de teste")
        self.assertGreater(len(lib.read_json(f"{d}/checagem.json")["history"]), n); self.assertTrue(os.path.exists(f"{d}/roteiro.v2.md"))

class Interface(unittest.TestCase):
    def test_sem_verde_no_css_e_tokens_centralizados(self):
        import colorsys
        html = open("site/template.html", encoding="utf-8").read(); css = html.split("<style>")[1].split("</style>")[0]
        cores = set(re.findall(r"#[0-9A-Fa-f]{6}\b", css))
        def hue(h):
            r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)); H, L, S = colorsys.rgb_to_hls(r, g, b); return H * 360, max(r, g, b) - min(r, g, b)
        verdes = [c for c in cores if hue(c)[1] > 0.08 and 70 <= hue(c)[0] <= 195]
        self.assertEqual(verdes, [], verdes)
        for base in ("#19243A", "#F7F4EE", "#A54B32", "#D9CFC2", "#292929"): self.assertIn(base.lower(), {c.lower() for c in cores})
        fora = [c for c in re.findall(r"#[0-9A-Fa-f]{6}\b", html.split("</style>")[1]) ]
        self.assertEqual(fora, [], "cores fora dos tokens, no HTML/JS: " + str(fora))
    def test_palavras_proibidas_de_cor_ausentes(self):
        html = open("site/template.html", encoding="utf-8").read().lower()
        for w in ("green", "teal", "emerald", "olive", "mint", "turquoise", "sage", "lime"): self.assertNotRegex(html, r"[:\s(]" + w + r"\b")
    def test_markdown_escapa_html_e_so_links_https(self):
        js = open("site/template.html", encoding="utf-8").read(); self.assertIn("esc(t).replace", js); self.assertIn("(https:\\/\\/", js)
if __name__ == "__main__": unittest.main()

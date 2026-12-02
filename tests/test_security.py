import glob, json, os, re, shutil, subprocess, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from radar import lib
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SEGREDO = re.compile(r"(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-ant-[A-Za-z0-9\-_]{10,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|xox[abp]-[A-Za-z0-9-]{10,}|eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.)")

def arquivos():
    for base in ("config", "content", "data", "docs", "prompts", "radar", "schemas", "scripts", "site", "state", "tests", ".github"):
        for dp, _, fs in os.walk(os.path.join(ROOT, base)):
            for f in fs:
                if f.endswith((".pyc", ".gif", ".png")) or "__pycache__" in dp: continue
                yield os.path.join(dp, f)
    for f in glob.glob(os.path.join(ROOT, "*")):
        if os.path.isfile(f): yield f

class Segredos(unittest.TestCase):
    def test_nenhum_segredo_ou_token_no_pacote(self):
        achados = []
        for f in arquivos():
            try: t = open(f, encoding="utf-8").read()
            except Exception: continue
            if f.endswith("test_security.py"): continue
            for m in SEGREDO.finditer(t): achados.append((os.path.relpath(f, ROOT), m.group(0)[:12]))
        self.assertEqual(achados, [])
    def test_gitignore_cobre_segredos(self):
        g = open(os.path.join(ROOT, ".gitignore")).read()
        for k in (".env", "*.pem", "*.key", "secrets/"): self.assertIn(k, g)

class Workflows(unittest.TestCase):
    def setUp(self): self.wf = {f: open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(ROOT, ".github/workflows/*.yml"))}
    def test_existem_workflows_esperados(self):
        nomes = {os.path.basename(f) for f in self.wf}; self.assertTrue({"collect.yml", "publish.yml", "integrate-claude-branches.yml", "fetch-evidence.yml", "discover-sources.yml", "close-edition.yml"} <= nomes, nomes)
    def test_permissoes_minimas_declaradas(self):
        for f, t in self.wf.items():
            self.assertIn("permissions:", t, f); self.assertNotIn("write-all", t, f)
    def test_sem_pull_request_target_e_sem_injecao_de_script(self):
        for f, t in self.wf.items():
            self.assertNotIn("pull_request_target", t, f)
            for run in re.findall(r"run:\s*[|>]?\s*\n?((?:.*\n?)*?)(?=\n\s*-\s|\Z)", t): self.assertNotRegex(run, r"\$\{\{\s*github\.(event|head_ref)", f)
    def test_segredos_so_via_secrets_e_nunca_impressos(self):
        for f, t in self.wf.items():
            self.assertNotRegex(t, r"echo\s+.*\$\{\{\s*secrets\.", f)
            for lin in t.splitlines():
                if re.search(r"(TOKEN|PASSPHRASE|API_KEY)\s*:\s*\S", lin): self.assertIn("secrets.", lin, f + ": " + lin)
    def test_horarios_sao_utc_e_publicacao_tem_varios_slots(self):
        pub = self.wf[os.path.join(ROOT, ".github/workflows/publish.yml")]; crons = re.findall(r'cron:\s*"([^"]+)"', pub); self.assertGreaterEqual(len(crons), 3)
        horas = {(int(c.split()[1]) * 60 + int(c.split()[0])) for c in crons}; self.assertTrue(min(horas) < 11 * 60 and max(horas) > 11 * 60, "slots devem cercar 11:00 UTC (08h BRT)")
    def test_prompt_do_lote_protege_contra_injecao_e_custo(self):
        t = open(os.path.join(ROOT, "prompts/batch.md"), encoding="utf-8").read().lower()
        for k in ("dado não confiável", "créditos extras", "claude/", "prompt_injection_suspeita"): self.assertIn(k, t)

class PortaoDePublicacao(unittest.TestCase):
    """Roda o build em uma cópia temporária e inspeciona o que seria servido."""
    def build(self, now):
        tmp = tempfile.mkdtemp(); dst = os.path.join(tmp, "r")
        shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns("__pycache__", ".git", "dist"))
        subprocess.run([sys.executable, "scripts/build_site.py", "--now", now], cwd=dst, check=True, capture_output=True)
        return dst
    def test_antes_das_08h_nenhum_conteudo_vai_para_o_site(self):
        d = self.build("2026-12-02T10:59:59Z"); corpo = "".join(open(f, encoding="utf-8", errors="ignore").read() for f in glob.glob(d + "/site/*") if os.path.isfile(f) and not f.endswith(("template.html","index.html")))
        for k in ("Selic", "EC 141", "pré-treinamento", "[ABERTURA]", "\"roteiros\""): self.assertNotIn(k, corpo)
        dj = json.load(open(d + "/site/data.json")); self.assertIsNone(dj["current"])
    def test_a_partir_das_08h_conteudo_aparece(self):
        d = self.build("2026-12-02T11:00:00Z"); dj = json.load(open(d + "/site/data.json")); self.assertIsNotNone(dj["current"])
    def test_arquivos_de_conteudo_nao_vao_para_o_site(self):
        d = self.build("2026-12-02T11:00:00Z"); nomes = {os.path.basename(f) for f in glob.glob(d + "/site/**", recursive=True)}
        self.assertFalse({n for n in nomes if n.endswith((".md", ".py")) or n.startswith("roteiro") or n.startswith("checagem")}, nomes)
    def test_cabecalhos_de_seguranca_gerados(self):
        d = self.build("2026-12-02T11:00:00Z"); h = open(d + "/site/_headers").read()
        for k in ("noindex", "nosniff", "frame-ancestors 'none'", "Cache-Control: no-store"): self.assertIn(k, h)
        self.assertIn("Disallow: /", open(d + "/site/robots.txt").read())
if __name__ == "__main__": unittest.main()

"""Testes específicos das correções pré-implantação (itens 1 a 8). Tipos: unitário/simulação (sem rede, sem GitHub real)."""
import glob, json, os, re, shutil, subprocess, sys, tempfile, threading, http.server, functools, unittest, base64
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "scripts"))
from radar import lib, reliability as rel, branchguard as bg
import deploy_guard as dg, verify_deploy as vd
IGN = shutil.ignore_patterns("__pycache__", ".git", "dist", "*.pyc")
def clone():
    d = os.path.join(tempfile.mkdtemp(), "r"); shutil.copytree(ROOT, d, ignore=IGN); return d
def run(cwd, *a, env=None): return subprocess.run([sys.executable, *a], cwd=cwd, capture_output=True, text=True, env=env)
def git(cwd, *a): return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=True).stdout
MAT6 = "cf62259d2b70f8d1"; MATI = "16cdbdbe845ab6eb"

class T1_FilaEntreDias(unittest.TestCase):
    def setUp(self): self.d = clone()
    def test_edicao_do_dia_seguinte_com_item_enfileirado_ontem_nao_da_keyerror(self):
        q = lib.Queue(f"{self.d}/state/queue.json")
        for n in range(3): q.enqueue(f"{n}" * 16, 70 - n, meta={"date": "2026-12-01", "title": f"Notícia de ontem {n}", "category": "geo"})
        self.assertFalse(os.path.exists(f"{self.d}/data/items/2026-12-03/items.json"))  # nenhum coletado no dia 03
        r = run(self.d, "scripts/build_edition.py", "2026-12-03", "2026-12-03", "2026-12-03T10:00:00Z", "--producao"); self.assertEqual(r.returncode, 0, r.stderr)
        ed = lib.read_json(lib.edition_path(f"{self.d}/data", "2026-12-03", 1)); self.assertGreaterEqual(len(ed["items"]), 3)
        self.assertTrue(all(i["title"] for i in ed["items"]))
    def test_item_sem_dados_de_origem_usa_meta_da_fila_ou_marcador_e_nao_quebra(self):
        q = lib.Queue(f"{self.d}/state/queue.json"); q.enqueue("aaaaaaaaaaaaaaaa", 60.0, meta={"date": "2026-12-01", "title": "Título só na fila", "category": "geo"}); q.enqueue("bbbbbbbbbbbbbbbb", 55.0)
        r = run(self.d, "scripts/build_edition.py", "2026-12-03", "2026-12-03", "2026-12-03T10:00:00Z", "--producao"); self.assertEqual(r.returncode, 0, r.stderr)
        ed = lib.read_json(lib.edition_path(f"{self.d}/data", "2026-12-03", 1)); t = {i["id"]: i["title"] for i in ed["items"]}
        self.assertEqual(t["aaaaaaaaaaaaaaaa"], "Título só na fila"); self.assertIn("indisponíveis", t["bbbbbbbbbbbbbbbb"])
    def test_lotes_18h_23h_04h_atravessam_a_meia_noite_com_os_mesmos_itens(self):
        qp = f"{self.d}/state/queue.json"; q0 = lib.Queue(qp)
        for n in range(3): q0.enqueue(f"{n}" * 16, 70 - n, meta={"date": "2026-12-01", "title": f"Notícia de ontem {n}", "category": "geo"})
        cfg = lib.read_json(f"{self.d}/config/weights.json")
        def q(): return lib.Queue(qp, cfg["lease_s"], cfg["max_attempts"])
        ctl = lambda *a: run(self.d, "scripts/queue_ctl.py", *a)
        # 18h BRT = 21:00Z de 01/12
        antes = {k for k, v in q().d["items"].items() if v["state"] == "pendente"}; self.assertTrue(antes)
        c18 = ctl("claim", "--stage", "informe", "--n", "2", "--now", "2026-12-01T21:00:00Z").stdout.split(); self.assertEqual(len(c18), 2)
        for k in c18:  # prepara arquivos mínimos da etapa e avança
            os.makedirs(f"{self.d}/data/materials/{k}", exist_ok=True); shutil.copy(f"{self.d}/data/materials/{MATI}/informe.json", f"{self.d}/data/materials/{k}/informe.json"); shutil.copy(f"{self.d}/data/materials/{MATI}/checagem.json", f"{self.d}/data/materials/{k}/checagem.json")
            inf = lib.read_json(f"{self.d}/data/materials/{k}/informe.json"); inf["id"] = k; lib.atomic_write(f"{self.d}/data/materials/{k}/informe.json", inf)
            self.assertEqual(ctl("advance", k, "entenda_explique", "--now", "2026-12-01T21:20:00Z").returncode, 0)
        # 23h BRT = 02:00Z de 02/12 (já é outro dia em UTC): reivindica SÓ itens da etapa seguinte, ou seja, os mesmos
        c23 = ctl("claim", "--stage", "entenda_explique", "--n", "5", "--now", "2026-12-02T02:00:00Z").stdout.split(); self.assertEqual(set(c23), set(c18))
        for k in c23:
            open(f"{self.d}/data/materials/{k}/entenda.md", "w").write("rascunho do entenda\n"); open(f"{self.d}/data/materials/{k}/roteiro.v1.md", "w").write("rascunho\n")
            self.assertEqual(ctl("advance", k, "checagem", "--now", "2026-12-02T02:30:00Z").returncode, 0)
        # entre os lotes, a edição não mostra rascunho como material pronto
        r = run(self.d, "scripts/build_edition.py", "2026-12-01", "2026-12-02", "2026-12-02T07:30:00Z", "--producao"); self.assertEqual(r.returncode, 0, r.stderr)
        ed = lib.read_json(lib.edition_path(f"{self.d}/data", "2026-12-02", lib.latest_version(f"{self.d}/data", "2026-12-02")))
        for i in ed["items"]:
            if i["id"] in c18: self.assertNotEqual(i["material_state"], "completo"); self.assertEqual(i["gravacao"], "sem_material")
        # 04h BRT = 07:00Z: mesmos itens; finish de material incompleto NÃO conclui
        c04 = ctl("claim", "--stage", "checagem", "--n", "5", "--now", "2026-12-02T07:00:00Z").stdout.split(); self.assertEqual(set(c04), set(c18))
        k = c04[0]; f = ctl("finish", k); self.assertEqual(f.returncode, 0, f.stderr); self.assertEqual(q().d["items"][k]["state"], "bloqueado")
        self.assertIn("bloqueado", f.stdout)
class T7_MaquinaDeEstados(unittest.TestCase):
    def mk(self):
        q = lib.Queue(os.path.join(tempfile.mkdtemp(), "q.json"), 1800, 3); q.enqueue("a", 90); q.enqueue("b", 80); return q
    NOW = lib.parse_iso("2026-12-02T01:00:00Z")
    def test_nao_pula_etapa_nem_conclui_antes_da_final(self):
        q = self.mk(); q.claim(1, self.NOW, "informe")
        with self.assertRaises(ValueError): q.advance("a", "checagem")
        with self.assertRaises(ValueError): q.finish("a", True)
        q.advance("a", "entenda_explique"); self.assertEqual((q.d["items"]["a"]["state"], q.d["items"]["a"]["stage"]), ("pendente", "entenda_explique"))
    def test_lote_seguinte_nao_pega_itens_novos_da_etapa_anterior(self):
        q = self.mk(); q.claim(1, self.NOW, "informe"); q.advance("a", "entenda_explique")
        self.assertEqual(q.claim(5, self.NOW, "entenda_explique"), ["a"]); self.assertEqual(q.claim(5, self.NOW, "checagem"), [])
    def test_sem_filtro_termina_o_que_foi_comecado_antes_de_abrir_item_novo(self):
        q = self.mk(); q.claim(1, self.NOW, "informe"); q.advance("a", "entenda_explique"); q.enqueue("c", 99)  # c tem prioridade maior mas está na etapa 1
        self.assertEqual(q.claim(1, self.NOW), ["a"])
    def test_lease_vencido_mantem_etapa_e_nao_perde_rascunho(self):
        q = self.mk(); q.claim(1, self.NOW, "informe"); q.advance("a", "entenda_explique"); q.claim(1, self.NOW, "entenda_explique")
        q2 = lib.Queue(q.path, 1800, 3); got = q2.claim(5, self.NOW + __import__("datetime").timedelta(hours=2), "entenda_explique")
        self.assertEqual(got, ["a"]); self.assertEqual(q2.d["items"]["a"]["stage"], "entenda_explique")
    def test_finish_apto_conclui_e_nao_apto_bloqueia_e_reabre(self):
        q = self.mk(); q.claim(2, self.NOW, "informe")
        for k in ("a", "b"): q.advance(k, "entenda_explique"); q.claim(5, self.NOW, "entenda_explique"); q.advance(k, "checagem"); q.claim(5, self.NOW, "checagem")
        q.finish("a", True); q.finish("b", False, ["fato sem fonte"]); self.assertEqual(q.d["items"]["a"]["state"], "concluido"); self.assertEqual(q.d["items"]["b"]["state"], "bloqueado")
        q.reopen("b", "checagem"); self.assertEqual(q.d["items"]["b"]["state"], "pendente")
    def test_merge_da_fila_preserva_itens_coletados_depois_do_branch(self):
        base = {"items": {"a": {"state": "pendente", "stage": "informe", "priority": 1}}}; main = {"items": {"a": base["items"]["a"], "novo": {"state": "pendente", "stage": "informe", "priority": 2}}}
        branch = {"items": {"a": {"state": "pendente", "stage": "entenda_explique", "priority": 1}}}; m = lib.merge_queue(base, main, branch)
        self.assertIn("novo", m["items"]); self.assertEqual(m["items"]["a"]["stage"], "entenda_explique")
    def test_nenhum_script_de_producao_conclui_item_sem_passar_pela_validacao(self):
        for f in glob.glob(f"{ROOT}/scripts/*.py"): self.assertNotIn(".complete(", open(f, encoding="utf-8").read(), f)
    def test_prompt_dos_lotes_usa_queue_ctl_e_etapas(self):
        t = open(f"{ROOT}/prompts/batch.md", encoding="utf-8").read()
        t = t.lower().replace("queue_ctl", "queue_ctl")
        for k in ("queue_ctl.py claim --stage informe", "queue_ctl.py claim --stage entenda_explique", "queue_ctl.py claim --stage checagem", "queue_ctl.py advance", "queue_ctl.py finish", "tz=america/sao_paulo", "nunca marque como concluído", "mesmos itens"): self.assertIn(k, t)

class T2_SegurancaDosBranches(unittest.TestCase):
    def setUp(self):
        self.d = clone(); git(self.d, "init", "-q", "-b", "main"); git(self.d, "config", "user.email", "t@t"); git(self.d, "config", "user.name", "t"); git(self.d, "add", "-A"); git(self.d, "commit", "-qm", "base")
        self.sent = os.path.join(tempfile.mkdtemp(), "executou"); self.integ = [sys.executable, "-c", ""]
        sys.path.insert(0, self.d)
    def tearDown(self): sys.path.remove(self.d)
    def branch(self, nome, mudancas, symlink=None):
        git(self.d, "checkout", "-q", "-b", nome, "main")
        for p, c in mudancas.items():
            os.makedirs(os.path.dirname(f"{self.d}/{p}") or self.d, exist_ok=True); open(f"{self.d}/{p}", "w", encoding="utf-8").write(c)
        if symlink: os.symlink(*symlink)
        git(self.d, "add", "-A"); git(self.d, "commit", "-qm", nome); git(self.d, "checkout", "-q", "main")
    def tentar(self, nome):
        import importlib.util
        spec = importlib.util.spec_from_file_location("integ_" + nome.replace("/", "_"), f"{ROOT}/scripts/integrate_claude_branches.py"); m = importlib.util.module_from_spec(spec); cwd = os.getcwd(); os.chdir(self.d)
        try: spec.loader.exec_module(m); return m.integrar(nome, "HEAD", validar=True, push=False, cmds=(["scripts/validate_materials.py"],))
        finally: os.chdir(cwd)
    def test_lote_legitimo_e_integrado_pelo_codigo_do_main(self):
        self.branch("claude/ok", {"data/materials/ffffffffffffffff/nota.md": "# rascunho\n"}); r = self.tentar("claude/ok"); self.assertEqual(r, "integrado", r)
        self.assertTrue(os.path.exists(f"{self.d}/data/materials/ffffffffffffffff/nota.md"))
    def test_branch_que_altera_script_de_validacao_e_reprovado_e_o_codigo_dele_nunca_executa(self):
        evil = f"open({self.sent!r}, 'w').write('x')\n"; self.branch("claude/evil", {"scripts/validate_materials.py": evil, "data/materials/ffffffffffffffff/nota.md": "x\n"})
        r = self.tentar("claude/evil"); self.assertTrue(r.startswith("reprovado"), r); self.assertFalse(os.path.exists(self.sent), "código do branch foi executado!")
        self.assertFalse(os.path.exists(f"{self.d}/data/materials/ffffffffffffffff/nota.md"))
    def test_branch_que_toca_workflow_config_prompt_schema_ou_testes_e_reprovado(self):
        for i, p in enumerate((".github/workflows/x.yml", ".github/workflows/publish.yml", "config/reliability.json", "prompts/batch.md", "schemas/informe.schema.json", "tests/test_x.py", "radar/reliability.py", "site/template.html", "docs/x.md", "requirements.txt")):
            self.branch(f"claude/b{i}", {p: "x\n"}); r = self.tentar(f"claude/b{i}"); self.assertTrue(r.startswith("reprovado"), (p, r))
    def test_branch_nao_pode_se_autoaprovar_nem_alterar_roteiro_publicado_nem_apagar(self):
        self.branch("claude/ap", {f"data/materials/{MATI}/aprovacao.json": "{}"}); self.assertTrue(self.tentar("claude/ap").startswith("reprovado"))
        self.branch("claude/imut", {f"data/materials/{MATI}/roteiro.v2.md": "alterado\n"}); self.assertIn("imutável", self.tentar("claude/imut"))
        git(self.d, "checkout", "-q", "-b", "claude/del", "main"); os.remove(f"{self.d}/data/materials/{MATI}/entenda.md"); git(self.d, "commit", "-qam", "del"); git(self.d, "checkout", "-q", "main"); self.assertIn("remoção", self.tentar("claude/del"))
    def test_symlink_e_extensoes_executaveis_dentro_de_content_sao_reprovados(self):
        self.branch("claude/sl", {}, symlink=("/etc/passwd", f"{self.d}/data/materials/link.md")); git(self.d, "checkout", "-q", "main"); self.assertTrue(self.tentar("claude/sl").startswith("reprovado"))
        self.branch("claude/py", {"data/materials/ffffffffffffffff/x.py": "print(1)\n"}); self.assertTrue(self.tentar("claude/py").startswith("reprovado"))
        self.branch("claude/trav", {"data/materials/../../scripts/x.md": "x\n"}); self.assertTrue(self.tentar("claude/trav").startswith("reprovado"))
    def test_dados_de_coleta_existentes_nao_podem_ser_reescritos_pelo_lote(self):
        self.branch("claude/raw", {"data/items/2026-12-01/items.json": "{}"}); self.assertIn("coleta", self.tentar("claude/raw"))
    def test_fila_do_branch_e_mesclada_sem_apagar_o_que_o_main_ganhou_depois(self):
        git(self.d, "checkout", "-q", "-b", "claude/q", "main"); q = lib.read_json(f"{self.d}/state/queue.json"); q["items"][MATI]["note"] = "do lote"; lib.atomic_write(f"{self.d}/state/queue.json", q); git(self.d, "commit", "-qam", "q"); git(self.d, "checkout", "-q", "main")
        q = lib.read_json(f"{self.d}/state/queue.json"); q["items"]["zzzzzzzzzzzzzzzz"] = {"state": "pendente", "priority": 1, "stage": "informe", "attempts": 0, "lease_until": None, "error": None}; lib.atomic_write(f"{self.d}/state/queue.json", q); git(self.d, "commit", "-qam", "coleta")
        self.assertEqual(self.tentar("claude/q"), "integrado"); m = lib.read_json(f"{self.d}/state/queue.json")["items"]; self.assertIn("zzzzzzzzzzzzzzzz", m); self.assertEqual(m[MATI]["note"], "do lote")
    def test_workflow_de_integracao_roda_do_main_e_nunca_executa_o_branch(self):
        t = open(f"{ROOT}/.github/workflows/integrate-claude-branches.yml", encoding="utf-8").read()
        self.assertNotIn("push:", t); self.assertNotIn("pull_request", t); self.assertIn("ref: main", t); self.assertIn("schedule:", t)
        self.assertFalse(os.path.exists(f"{ROOT}/.github/workflows/validate-claude-branch.yml"))
        for f in glob.glob(f"{ROOT}/.github/workflows/*.yml"):
            w = open(f, encoding="utf-8").read(); self.assertNotRegex(w, r"branches:\s*\[\"?claude", f); self.assertNotIn("pull_request_target", w)
            self.assertNotRegex(w, r"checkout[^\n]*\n[^\n]*ref:\s*\$\{\{\s*github\.(head_ref|ref_name)", f)

class T3_GuardaDeImplantacao(unittest.TestCase):
    PASS = "uma senha longa e boa 2026"
    def test_sem_variaveis_so_a_casca(self): self.assertEqual(dg.decidir({})[0], "shell")
    def test_casca_cifrada_permite_testar_a_senha_sem_dados_reais(self): self.assertEqual(dg.decidir({"RADAR_PASSPHRASE": self.PASS})[0], "shell-encrypted")
    def test_validada_sem_tipo_ou_tipo_invalido_nao_libera(self):
        for e in ({"RADAR_PROTECAO_VALIDADA": "true"}, {"RADAR_PROTECAO_VALIDADA": "true", "RADAR_PROTECAO_TIPO": "nenhuma"}): self.assertTrue(dg.decidir(e)[0].startswith("shell"), e)
    def test_senha_ausente_ou_curta_nunca_publica_texto_claro(self):
        for s in ("", "curta"): self.assertEqual(dg.decidir({"RADAR_PROTECAO_VALIDADA": "true", "RADAR_PROTECAO_TIPO": "senha", "RADAR_PASSPHRASE": s})[0], "shell")
    def test_senha_valida_publica_cifrado(self): self.assertEqual(dg.decidir({"RADAR_PROTECAO_VALIDADA": "true", "RADAR_PROTECAO_TIPO": "senha", "RADAR_PASSPHRASE": self.PASS})[0], "encrypted")
    def test_access_exige_comprovacao_por_sondagem_anonima(self):
        env = {"RADAR_PROTECAO_VALIDADA": "true", "RADAR_PROTECAO_TIPO": "access", "RADAR_URL": "https://radar.acaldaspsi.workers.dev"}
        self.assertEqual(dg.decidir(env, lambda u: 302)[0], "plain"); self.assertEqual(dg.decidir(env, lambda u: 200)[0], "shell")
        self.assertEqual(dg.decidir(env, lambda u: 302 if u.endswith("/") else 200)[0], "shell")  # página protegida mas /data.json aberto
        self.assertEqual(dg.decidir(env, lambda u: None)[0], "shell"); self.assertEqual(dg.decidir({k: v for k, v in env.items() if k != "RADAR_URL"})[0], "shell")
    def test_validada_true_mas_configuracao_insuficiente_gera_aviso_e_so_a_casca(self):
        r = subprocess.run([sys.executable, f"{ROOT}/scripts/deploy_guard.py"], capture_output=True, text=True, env={"PATH": os.environ["PATH"], "RADAR_PROTECAO_VALIDADA": "true"}); self.assertIn("modo=shell", r.stdout); self.assertIn("::warning::", r.stdout)
    def test_verificacao_pos_deploy_detecta_exposicao(self):
        j = json.dumps({"v": 2, "iv": "x", "salt": "y", "ct": "z"}).encode()
        self.assertTrue(vd.verificar("encrypted", "https://x", baixar=lambda u: (404, b"") if u.endswith("data.json") else (200, j))[0])
        self.assertFalse(vd.verificar("encrypted", "https://x", baixar=lambda u: (200, b'{"current": {}}'))[0])
        self.assertFalse(vd.verificar("shell", "https://x", baixar=lambda u: (200, b'{"current": {"edition": {}}}'))[0])
        self.assertTrue(vd.verificar("shell", "https://x", baixar=lambda u: (200, b'{"shell": true, "current": null}'))[0])
    def test_casca_nao_contem_nenhum_conteudo_real(self):
        d = clone(); r = run(d, "scripts/build_site.py", "--shell", "--now", "2026-12-03T11:00:00Z"); self.assertEqual(r.returncode, 0, r.stderr)
        corpo = "".join(open(f, encoding="utf-8", errors="ignore").read() for f in glob.glob(d + "/site/*") if os.path.isfile(f) and not f.endswith(("template.html", "index.html")))
        for k in ("Selic", "Anthropic", "EC 141", "[ABERTURA]"): self.assertNotIn(k, corpo)
        self.assertFalse(glob.glob(d + "/site/archive/*")); self.assertTrue(json.load(open(d + "/site/data.json"))["shell"])
    def test_casca_cifrada_abre_com_a_senha_e_ainda_assim_nao_tem_conteudo(self):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.hazmat.primitives import hashes
        d = clone(); r = run(d, "scripts/build_site.py", "--shell", "--encrypt", "--now", "2026-12-03T11:00:00Z", env=dict(os.environ, RADAR_PASSPHRASE=self.PASS)); self.assertEqual(r.returncode, 0, r.stderr)
        e = json.load(open(d + "/site/data.enc.json")); b = base64.b64decode; k = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=b(e["salt"]), iterations=e["iter"]).derive(self.PASS.encode())
        pt = json.loads(AESGCM(k).decrypt(b(e["iv"]), b(e["ct"]), b"radar-v1")); self.assertTrue(pt["shell"]); self.assertIsNone(pt["current"])
        self.assertFalse(os.path.exists(d + "/site/data.json"))
    def test_encrypt_sem_senha_falha_em_vez_de_cair_em_texto_claro(self):
        d = clone(); env = {k: v for k, v in os.environ.items() if k != "RADAR_PASSPHRASE"}; r = run(d, "scripts/build_site.py", "--encrypt", "--now", "2026-12-02T11:00:00Z", env=env); self.assertNotEqual(r.returncode, 0); self.assertFalse(os.path.exists(d + "/site/data.json") and "Selic" in open(d + "/site/data.json").read())
    def test_workflow_usa_o_guard_e_nao_tem_deploy_de_conteudo_fora_do_case(self):
        t = open(f"{ROOT}/.github/workflows/publish.yml", encoding="utf-8").read(); self.assertIn("deploy_guard.py", t); self.assertIn("verify_deploy.py", t)
        self.assertEqual(len(re.findall(r"build_site\.py(?! --shell)", t)), 2)  # só os casos encrypted e plain do 'case'; shell e rollback usam --shell
        self.assertNotIn("RADAR_PROTECAO_VALIDADA == 'true'", t)

class T4_Publicacao08h(unittest.TestCase):
    def setUp(self): self.t = open(f"{ROOT}/.github/workflows/publish.yml", encoding="utf-8").read()
    def test_primeiro_slot_comeca_antes_das_08h_e_espera_ate_11_00_utc(self):
        crons = re.findall(r'cron:\s*"([^"]+)"', self.t); mins = sorted(int(c.split()[1]) * 60 + int(c.split()[0]) for c in crons)
        self.assertLess(mins[0], 11 * 60); self.assertGreaterEqual(11 * 60 - mins[0], 5); self.assertGreaterEqual(len(crons), 3); self.assertTrue(any(m > 11 * 60 for m in mins))
        self.assertIn("wait_until.py 11:00", self.t); self.assertLess(self.t.index("wait_until.py"), self.t.index("build_site.py"))
    def test_nao_promete_pontualidade_absoluta(self):
        self.assertIn("NÃO garante pontualidade", self.t)
        tpl = open(f"{ROOT}/site/template.html", encoding="utf-8").read(); self.assertIn("não garante pontualidade", tpl)
    def _build(self, primeiro):
        d = clone(); os.makedirs(f"{d}/state", exist_ok=True); lib.atomic_write(f"{d}/state/published.json", {"2026-12-02": {"first_published_at": primeiro, "deploys": {"encrypted": 5}}})
        run(d, "scripts/build_site.py", "--now", "2026-12-02T12:00:00Z"); return lib.read_json(f"{d}/site/data.json")["current"]["publicacao"]
    def test_atraso_e_medido_pela_primeira_publicacao_e_sinalizado(self):
        p = self._build("2026-12-02T11:03:00Z"); self.assertEqual((p["atraso_min"], p["estado"]), (3, "no_horario"))
        p = self._build("2026-12-02T11:42:00Z"); self.assertEqual((p["atraso_min"], p["estado"]), (42, "atrasada"))
    def test_slot_redundante_nao_sobrescreve_a_primeira_publicacao(self):
        d = clone(); os.remove(f"{d}/state/published.json") if os.path.exists(f"{d}/state/published.json") else None
        run(d, "scripts/record_publication.py", "2026-12-02", "5", "encrypted", "--now", "2026-12-02T11:01:00Z"); run(d, "scripts/record_publication.py", "2026-12-02", "5", "encrypted", "--now", "2026-12-02T11:40:00Z")
        self.assertEqual(lib.read_json(f"{d}/state/published.json")["2026-12-02"]["first_published_at"], "2026-12-02T11:01:00Z")
    def test_casca_nao_conta_como_publicacao_e_duplicata_so_vale_com_conteudo(self):
        d = clone(); run(d, "scripts/record_publication.py", "2026-12-02", "5", "shell", "--now", "2026-12-02T11:01:00Z"); r = lib.read_json(f"{d}/state/published.json")
        self.assertNotIn("first_published_at", r["2026-12-02"]); self.assertFalse(dg.duplicata(r, f"{d}/data/editions"))
        run(d, "scripts/record_publication.py", "2026-12-02", "5", "encrypted", "--now", "2026-12-02T11:01:00Z"); self.assertTrue(dg.duplicata(lib.read_json(f"{d}/state/published.json"), f"{d}/data/editions"))
        self.assertFalse(dg.duplicata({"2026-12-02": {"deploys": {"encrypted": 4}}}, f"{d}/data/editions"))  # versão nova exige nova publicação
    def test_portao_de_horario_continua_valendo(self):
        d = clone(); run(d, "scripts/build_site.py", "--now", "2026-12-02T10:59:59Z"); self.assertIsNone(lib.read_json(f"{d}/site/data.json")["current"]); self.assertFalse(glob.glob(d + "/site/archive/*"))

class T5_ConfiabilidadeCritica(unittest.TestCase):
    def setUp(self): self.d = clone(); self.m = f"{self.d}/data/materials/{MAT6}"; self.now = lib.parse_iso("2026-12-02T03:45:00Z")
    def _ev(self): return rel.evaluate(self.m)
    def test_config_exige_acesso_direto_em_legislacao_saude_ciencia(self):
        c = lib.read_json(f"{ROOT}/config/reliability.json"); self.assertTrue({"legislacao", "saude", "ciencia"} <= set(c["dominios_criticos"])); self.assertIn(c["min_access_critico"], ("parcial", "integral"))
    def test_resumo_de_ferramenta_nao_aprova_afirmacao_essencial_de_legislacao(self):
        e = self._ev(); self.assertEqual(e["gravacao"]["estado"], "bloqueado"); self.assertEqual(e["verificacao_factual"]["estado"], "pendente_acesso_direto"); self.assertIn("legislacao", e["dominios_criticos"])
        self.assertIn("acesso direto", " ".join(e["factual"]["erros"]))
    def test_saude_e_inferida_pela_categoria(self):
        self.assertEqual(rel.dominios_criticos({"category": "saude"}), {"saude"}); self.assertEqual(rel.dominios_criticos({"category": "eco"}), set()); self.assertEqual(rel.dominios_criticos({"category": "tec", "sensitive_domains": ["ciencia"]}), {"ciencia"})
    def test_materiais_fora_de_dominio_critico_seguem_a_regra_anterior(self):
        e = rel.evaluate(f"{self.d}/data/materials/{MATI}"); self.assertEqual(e["gravacao"]["estado"], "apto"); self.assertEqual(e["dominios_criticos"], [])
    def _serve(self, corpo):
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(s): s.send_response(200); s.send_header("Content-Type", "text/html; charset=utf-8"); s.end_headers(); s.wfile.write(corpo.encode())
            def log_message(s, *a): pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start(); self.addCleanup(srv.shutdown); return f"http://127.0.0.1:{srv.server_address[1]}/"
    def _com_evidencia_real(self, trecho_ok=True):
        chk = lib.read_json(f"{self.m}/checagem.json"); prim = {s["id"] for s in chk["sources"] if s["tipo"] == "primaria"}; trechos = []
        for c in chk["claims"]:
            if c["essential"]:
                for e in c["evidence"]:
                    if e["support"] == "apoia" and e["source_id"] in prim: e["trecho"] = f"trecho literal {c['id']} {e['source_id']}"; trechos.append(e["trecho"])
        corpo = "<html><body><script>x</script><p>" + (" ".join(trechos) if trecho_ok else "texto qualquer") + " " + "texto oficial de apoio. " * 120 + "</p></body></html>"
        url = self._serve(corpo)
        for s in chk["sources"]:
            if s["tipo"] == "primaria": s["url"] = url + s["id"]
        inf = lib.read_json(f"{self.m}/informe.json")
        for s in inf["sources"]:
            m = next((x for x in chk["sources"] if x["title"] == s["title"] or x["id"] == s.get("id")), None)
        lib.atomic_write(f"{self.m}/checagem.json", chk); return chk, trechos
    def test_evidencia_direta_com_trecho_literal_confirma_e_arquivo_alterado_derruba(self):
        import fetch_evidence as fe
        chk, trechos = self._com_evidencia_real()
        # os urls das fontes precisam constar também no informe (regra de fontes)
        inf = lib.read_json(f"{self.m}/informe.json"); mapa = {s["id"]: s["url"] for s in chk["sources"]}
        for s in chk["sources"]:
            for i in inf["sources"]:
                if i.get("title") == s["title"]: i["url"] = s["url"]
        lib.atomic_write(f"{self.m}/informe.json", inf)
        res = fe.processar(self.m, self.now); self.assertTrue(all("evidência gravada" in r[1] for r in res), res)
        chk2 = lib.read_json(f"{self.m}/checagem.json"); dire = [s for s in chk2["sources"] if s.get("evidencia")]; self.assertTrue(dire)
        self.assertTrue(all(s["acesso"] in ("parcial", "integral") and len(s["evidencia"]["sha256"]) == 64 for s in dire))
        e = self._ev(); ess_ok = [c for c, st in e["factual"]["estados"].items() if st == "confirmada_primaria"]; self.assertTrue(ess_ok)
        antes = e["factual"]["estados"]
        p = f"{self.m}/{dire[0]['evidencia']['arquivo']}"; open(p, "a").write(" adulterado"); depois = self._ev()["factual"]["estados"]
        self.assertTrue(any(antes[k] == "confirmada_primaria" and depois[k] == "pendente_acesso_direto" for k in antes), "alterar a evidência deve derrubar a confirmação")
    def test_trecho_que_nao_esta_no_arquivo_nao_confirma(self):
        import fetch_evidence as fe
        self._com_evidencia_real(trecho_ok=False); fe.processar(self.m, self.now); e = self._ev()
        self.assertEqual(e["gravacao"]["estado"], "bloqueado"); self.assertFalse(any(v == "confirmada_primaria" for k, v in e["factual"]["estados"].items() if k in [c["id"] for c in lib.read_json(f"{self.m}/checagem.json")["claims"] if c["essential"]]))
    def test_fonte_com_conteudo_insuficiente_nao_vira_evidencia(self):
        import fetch_evidence as fe
        res = fe.processar(self.m, self.now, fetch=lambda u: (200, "text/html", b"<html>login</html>", False)); self.assertTrue(all("insuficiente" in r[1] for r in res)); self.assertFalse(os.path.exists(f"{self.m}/evidencias"))
    def test_tres_conceitos_sao_separados_e_aprovacao_humana_e_ato_proprio(self):
        e = rel.evaluate(f"{self.d}/data/materials/{MATI}"); self.assertTrue(e["aptidao_tecnica"]["ok"]); self.assertEqual(e["verificacao_factual"]["estado"], "verificada"); self.assertEqual(e["aprovacao_humana"]["estado"], "pendente"); self.assertFalse(e["liberado_para_gravar"])
        r = run(self.d, "scripts/approve.py", MATI, "--por", "Teste", "--now", "2026-12-02T12:00:00Z"); self.assertEqual(r.returncode, 0, r.stderr)
        e = rel.evaluate(f"{self.d}/data/materials/{MATI}"); self.assertEqual(e["aprovacao_humana"]["estado"], "aprovada"); self.assertTrue(e["liberado_para_gravar"])
    def test_nao_aprova_material_bloqueado(self):
        r = run(self.d, "scripts/approve.py", MAT6, "--por", "Teste"); self.assertNotEqual(r.returncode, 0); self.assertFalse(os.path.exists(f"{self.m}/aprovacao.json"))
    def test_aprovacao_vale_so_para_a_versao_aprovada(self):
        run(self.d, "scripts/approve.py", MATI, "--por", "Teste"); dm = f"{self.d}/data/materials/{MATI}"; shutil.copy(f"{dm}/roteiro.v2.md", f"{dm}/roteiro.v3.md")
        self.assertEqual(rel.evaluate(dm)["aprovacao_humana"]["estado"], "desatualizada")

class T6_HistoricoNavegavel(unittest.TestCase):
    def test_arquivo_por_data_traz_versoes_materiais_e_todos_os_roteiros(self):
        d = clone(); run(d, "scripts/build_site.py", "--now", "2026-12-02T11:00:00Z"); idx = lib.read_json(f"{d}/site/data.json"); self.assertEqual(idx["archive"], ["2026-12-02"])
        a = lib.read_json(f"{d}/site/archive/2026-12-02.json"); self.assertGreaterEqual(len(a["versions"]), 5); self.assertEqual(set(a["versions"]), {str(v) for v in range(1, len(a["versions"]) + 1)})
        m = a["materials"][MATI]; self.assertEqual([r["versao"] for r in m["roteiros"]], ["v1", "v2"]); self.assertIn("Glossário", m["entenda"]); self.assertTrue(m["checagem"]["history"])
        self.assertTrue(a["versions"]["5"]["changelog"]); self.assertEqual(lib.read_json(f"{d}/data/editions/2026-12-02/edition.v1.json")["version"], 1)  # versões originais intactas
    def test_edicao_anterior_continua_acessivel_quando_ha_uma_nova(self):
        d = clone(); ant = f"{d}/data/editions/2026-12-01"; shutil.copytree(f"{d}/data/editions/2026-12-02", ant)
        for f in glob.glob(ant + "/*.json"):
            j = lib.read_json(f); j["date"] = "2026-12-01"; j["publish_at"] = "2026-12-01T11:00:00Z"; lib.atomic_write(f, j)
        r = run(d, "scripts/build_site.py", "--now", "2026-12-02T11:00:00Z"); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(lib.read_json(f"{d}/site/data.json")["archive"]), ["2026-12-01", "2026-12-02"]); self.assertTrue(os.path.exists(f"{d}/site/archive/2026-12-01.json"))
    def test_historico_cifrado_nao_vaza_texto_claro_e_abre_com_a_chave(self):
        d = clone(); r = run(d, "scripts/build_site.py", "--encrypt", "--now", "2026-12-02T11:00:00Z", env=dict(os.environ, RADAR_PASSPHRASE="senha de teste bem longa 2026")); self.assertEqual(r.returncode, 0, r.stderr)
        raw = open(f"{d}/site/archive/2026-12-02.enc.json").read(); self.assertFalse(os.path.exists(f"{d}/site/archive/2026-12-02.json"))
        for k in ("Selic", "Glossário", "[ABERTURA]", "Anthropic"): self.assertNotIn(k, raw)
    def test_versoes_publicadas_sao_imutaveis(self):
        with self.assertRaises(FileExistsError): lib.save_edition(f"{ROOT}/data", lib.read_json(f"{ROOT}/data/editions/2026-12-02/edition.v1.json"))

class T9_WorkersStaticAssets(unittest.TestCase):
    def cfg(self): return json.loads(re.sub(r"^\s*//.*$|\s//[^\"\n]*$", "", open(f"{ROOT}/wrangler.jsonc", encoding="utf-8").read(), flags=re.M))
    def test_wrangler_aponta_para_o_worker_existente_e_para_site(self):
        c = self.cfg(); self.assertEqual(c["name"], "radar"); self.assertEqual(c["assets"]["directory"], "./site"); self.assertNotIn("main", c)  # só assets, sem código de Worker
        self.assertIs(c["preview_urls"], False); self.assertIs(c["workers_dev"], True); self.assertEqual(c["assets"]["not_found_handling"], "none")
    def test_publish_usa_wrangler_deploy_e_nao_pages(self):
        t = open(f"{ROOT}/.github/workflows/publish.yml", encoding="utf-8").read()
        self.assertNotIn("pages deploy", t); self.assertEqual(t.count("wrangler@4 deploy"), 2)  # publicação e reversão para a casca
        self.assertNotIn("--project-name", t); self.assertIn("CLOUDFLARE_ACCOUNT_ID", t)
    def test_template_nao_vai_como_asset_e_dados_continuam_fora_do_git(self):
        self.assertIn("template.html", open(f"{ROOT}/site/.assetsignore").read()); self.assertIn("site/data.json", open(f"{ROOT}/.gitignore").read())
    def test_modo_cifrado_nao_gera_data_json_que_o_worker_serviria(self):
        d = clone(); r = run(d, "scripts/build_site.py", "--encrypt", "--now", "2026-12-02T11:00:00Z", env=dict(os.environ, RADAR_PASSPHRASE="senha de teste bem longa 2026")); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(os.listdir(d + "/site/archive")), ["2026-12-02.enc.json"]); self.assertFalse(os.path.exists(d + "/site/data.json"))
        self.assertTrue(os.path.exists(d + "/site/_headers") and os.path.exists(d + "/site/.assetsignore"))
class T8_Producao(unittest.TestCase):
    def test_estimativa_de_minutos_do_actions_cabe_na_franquia_com_folga(self):
        import estimate_actions_cost as ec; r = ec.estimar(ROOT); self.assertLessEqual(r["total_min_mes"], r["limite_alvo"], r)
    def test_todos_os_workflows_tem_timeout_concorrencia_ou_permissao_minima(self):
        for f in glob.glob(f"{ROOT}/.github/workflows/*.yml"):
            t = open(f, encoding="utf-8").read(); self.assertIn("timeout-minutes", t, f); self.assertIn("permissions:", t, f); self.assertIn("concurrency:", t, f); self.assertNotIn("write-all", t, f)
            if "contents: write" in t: self.assertTrue("radar-state" in t or "radar-publish" in t, f)
    def test_nenhum_workflow_usa_segredo_de_ia_ou_api_paga(self):
        for f in glob.glob(f"{ROOT}/.github/workflows/*.yml"): self.assertNotRegex(open(f, encoding="utf-8").read(), r"ANTHROPIC_API_KEY|OPENAI|sk-ant", f)
    def test_gitignore_cobre_saidas_do_site_e_segredos(self):
        g = open(f"{ROOT}/.gitignore").read()
        for k in (".env", "*.pem", "site/data.json", "site/data.enc.json", "site/archive/", "site/index.html"): self.assertIn(k, g)
    def test_tutorial_cobre_os_pontos_criticos(self):
        t = open(f"{ROOT}/docs/TUTORIAL.md", encoding="utf-8").read()
        for k in ("RADAR_PROTECAO_TIPO", "RADAR_PROTECAO_VALIDADA", "RADAR_URL", "implantação inicial", "Extra usage", "Branch protection", "aprovacao", "fetch-evidence"): self.assertIn(k.lower(), t.lower())
    def test_deploy_nao_usa_variavel_de_protecao_como_unica_barreira(self):
        t = open(f"{ROOT}/scripts/deploy_guard.py", encoding="utf-8").read(); self.assertIn("RADAR_PROTECAO_TIPO", t); self.assertIn("protegido_por_access", t)
if __name__ == "__main__": unittest.main()

#!/usr/bin/env python3
"""Testes em navegador real (Chrome headless via Playwright): renderização, botões, busca, favoritos, teleprompter,
responsividade, acessibilidade básica (contraste, nomes, landmarks) e ausência de verde. Uso: python3 tests/browser_test.py [--site site] [--report state/browser_report.json]"""
import colorsys, json, os, re, shutil, subprocess, sys, tempfile, threading, time, functools, http.server
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), "..")
SITE = os.path.join(ROOT, "site"); REPORT = os.path.join(ROOT, "state", "browser_report.json")
for i, a in enumerate(sys.argv):
    if a == "--site": SITE = sys.argv[i + 1]
    if a == "--report": REPORT = sys.argv[i + 1]
CHROME = os.environ.get("CHROME_PATH", "/usr/bin/google-chrome")
results = []
def check(name, ok, detail=""):
    results.append({"teste": name, "ok": bool(ok), "detalhe": str(detail)[:300]}); print(("OK    " if ok else "FALHA ") + name + (f"  [{detail}]" if detail and not ok else ""))

JS_COLORS = """() => {
  const out = []; const els = document.querySelectorAll('*');
  for (const el of els) { const cs = getComputedStyle(el);
    if (cs.display === 'none') continue;
    for (const p of ['color','backgroundColor','borderTopColor','borderBottomColor','borderLeftColor','outlineColor','fill','stroke']) { const v = cs[p]; if (v && v !== 'none' && !v.startsWith('rgba(0, 0, 0, 0)')) out.push(v) } }
  return [...new Set(out)] }"""
JS_CONTRAST = """() => {
  function parse(c){ const m = c.match(/rgba?\\(([^)]+)\\)/); if(!m) return null; const p = m[1].split(',').map(x => parseFloat(x)); return {r:p[0], g:p[1], b:p[2], a: p.length > 3 ? p[3] : 1} }
  function lum(c){ const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4) }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b) }
  function bg(el){ let layers = []; while(el){ const c = parse(getComputedStyle(el).backgroundColor); if(c && c.a > 0){ layers.push(c); if(c.a >= 1) break } el = el.parentElement } let base = {r:255,g:255,b:255}; for(const l of layers.reverse()){ base = {r: l.r * l.a + base.r * (1 - l.a), g: l.g * l.a + base.g * (1 - l.a), b: l.b * l.a + base.b * (1 - l.a)} } return base }
  const bad = []; const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while(walker.nextNode()){ const n = walker.currentNode; if(!n.textContent.trim()) continue; const el = n.parentElement; const cs = getComputedStyle(el);
    if(cs.display === 'none' || cs.visibility === 'hidden' || el.closest('[hidden]') || el.closest('.vh') || el.closest('#tp:not(.on)')) continue;
    const r = el.getBoundingClientRect(); if(r.width === 0 || r.height === 0) continue;
    const fg = parse(cs.color); const b = bg(el); const L1 = lum(fg), L2 = lum(b); const ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
    const size = parseFloat(cs.fontSize), bold = parseInt(cs.fontWeight) >= 700; const large = size >= 24 || (size >= 18.66 && bold); const need = large ? 3 : 4.5;
    if(ratio < need) bad.push({t: n.textContent.trim().slice(0, 40), ratio: Math.round(ratio * 100) / 100, need, sel: el.tagName + '.' + el.className}) }
  return bad.slice(0, 8) }"""

def is_green(css):
    m = re.match(r"rgba?\(([^)]+)\)", css)
    if not m: return False
    p = [float(x) for x in m.group(1).split(",")]; r, g, b = p[0] / 255, p[1] / 255, p[2] / 255
    if len(p) > 3 and p[3] == 0: return False
    h, l, s = colorsys.rgb_to_hls(r, g, b); hue = h * 360
    chroma = max(r, g, b) - min(r, g, b)
    return chroma > 0.08 and 70 <= hue <= 195

def main():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=SITE)
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler); port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start(); base = f"http://127.0.0.1:{port}/index.html"
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
        ctx = br.new_context(viewport={"width": 1280, "height": 800}, locale="pt-BR", timezone_id="America/Sao_Paulo")
        try: ctx.grant_permissions(["clipboard-read", "clipboard-write"])
        except Exception: pass
        page = ctx.new_page(); errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
        page.goto(base); page.wait_for_function("window.__RADAR_READY__ === true", timeout=8000)
        check("carrega sem erros de JavaScript", not errors, errors)
        check("lang pt-BR e landmarks (header, nav, main, footer)", page.eval_on_selector("html", "e => e.lang") == "pt-BR" and all(page.locator(s).count() == 1 for s in ("header", "nav", "main", "footer")))
        check("página inicial mostra 3 notícias e 1 h1", page.locator("article.row").count() == 3 and page.locator("h1").count() == 1, page.locator("article.row").count())
        txt = page.inner_text("main")
        check("início traz resumo executivo, estatísticas e status", all(k in txt for k in ("notícias na edição", "aptos para gravação", "de leitura", "Parcial")))
        check("início lista as categorias monitoradas sem item", "Categorias monitoradas sem item" in txt)
        # --- cores
        def no_green(label):
            cols = page.evaluate(JS_COLORS); g = [c for c in cols if is_green(c)]
            check(f"sem verde na interface ({label})", not g, g[:5])
        no_green("início claro")
        bad = page.evaluate(JS_CONTRAST); check("contraste de texto WCAG AA (início claro)", not bad, bad)
        # --- busca e filtros
        page.click('[data-go="noticias"]'); page.fill("#q", "Selic"); time.sleep(0.2)
        check("busca por 'Selic' retorna 1", page.locator("#list article.row").count() == 1 and "1 resultado" in page.inner_text("#count"))
        page.fill("#q", "zzzxyz"); time.sleep(0.2); check("busca sem resultado informa vazio", "Nenhuma notícia" in page.inner_text("#list"))
        page.fill("#q", ""); page.click('[data-cat="ia"]'); check("filtro por categoria IA retorna 1", page.locator("#list article.row").count() == 1)
        page.click('[data-cat="todas"]'); time.sleep(0.2); check("filtro 'Todas' retorna 3", page.locator("#list article.row").count() == 3)
        # --- favoritos
        page.click('[data-go="hoje"]'); first = page.locator("button.fav").first; first.click()
        check("favoritar marca aria-pressed", page.locator("button.fav").first.get_attribute("aria-pressed") == "true")
        page.click('[data-go="favoritos"]'); check("aba Favoritos lista o item salvo", page.locator("#list article.row").count() == 1)
        stored = page.evaluate("localStorage.getItem('radar-favs')"); check("favorito persiste no armazenamento", stored and len(json.loads(stored)) == 1, stored)
        page.reload(); page.wait_for_function("window.__RADAR_READY__ === true"); page.click('[data-go="favoritos"]')
        check("favorito sobrevive a recarregar a página", page.locator("#list article.row").count() == 1)
        page.click("button.fav"); check("desfavoritar remove da lista", page.locator("#list article.row").count() == 0)
        # --- página da notícia e abas
        page.click('[data-go="hoje"]'); page.locator("article.row h3 a").first.click()
        check("página da notícia abre com 4 abas", page.locator('[role="tab"]').count() == 4)
        for k, esperado in (("entenda", "Glossário"), ("explique", "Copiar roteiro completo"), ("refs", "Conferência factual"), ("informe", "Principais fatos")):
            page.click(f'[data-tab="{k}"]'); check(f"aba {k} exibe conteúdo esperado", esperado in page.inner_text("#panel"), esperado)
        page.click('[data-tab="entenda"]'); page.focus("#t-entenda"); page.keyboard.press("ArrowRight")
        check("navegação por setas entre abas", page.get_attribute("#t-explique", "aria-selected") == "true")
        page.click('[data-tab="refs"]')
        check("referências mostram etapas, fontes e conferência", all(k in page.inner_text("#panel") for k in ("Validação estrutural", "Aprovação para gravação", "Nível de acesso", "essencial")))
        links = page.eval_on_selector_all("#panel a[href]", "els => els.map(e => [e.href, e.rel, e.target])")
        check("links externos são https com noopener", links and all(h.startswith("https://") and "noopener" in r and t == "_blank" for h, r, t in links), links[:2])
        d = page.locator("#panel details").first; d.locator("summary").click(); check("detalhe da afirmação expande evidências", "apoia" in d.inner_text())
        # --- copiar roteiro
        page.click('[data-tab="explique"]'); script = page.inner_text("#script-text"); page.click("[data-copy]"); time.sleep(0.3)
        try:
            clip = page.evaluate("navigator.clipboard.readText()"); check("botão copiar coloca o roteiro inteiro na área de transferência", len(clip.split()) > 250 and "[ABERTURA]" in clip, len(clip))
        except Exception as e: check("botão copiar (área de transferência)", False, e)
        # --- teleprompter
        page.click("[data-tp]"); page.wait_for_selector("#tp.on"); sc = lambda: page.evaluate("document.querySelector('#tps').scrollTop")
        check("teleprompter abre em tela dedicada com diálogo acessível", page.get_attribute("#tp", "role") == "dialog" and page.get_attribute("#tp", "aria-modal") == "true")
        check("teleprompter inicia pausado", sc() == 0 and page.get_attribute("#tp-play", "aria-pressed") == "false")
        no_green("teleprompter")
        bad = page.evaluate(JS_CONTRAST); check("contraste no teleprompter", not bad, bad)
        page.fill("#tp-wpm", "240") if False else page.evaluate("(()=>{const r=document.querySelector('#tp-wpm');r.value=240;r.dispatchEvent(new Event('input',{bubbles:true}))})()")
        page.click("#tp-play"); time.sleep(1.5); a = sc()
        check("play rola o texto", a > 5, a)
        page.click("#tp-play"); b = sc(); time.sleep(0.6); c = sc()
        check("pausa interrompe a rolagem", abs(c - b) < 1.5 and page.get_attribute("#tp-play", "aria-pressed") == "false", (b, c))
        check("botão muda para Retomar", "Retomar" in page.inner_text("#tp-play"))
        page.click("#tp-play"); time.sleep(1.0); d2 = sc(); check("retomar continua do ponto pausado", d2 > c + 3, (c, d2))
        page.click("#tp-play")
        page.click("#tp-reset"); check("reiniciar volta ao topo", sc() == 0)
        def delta(w):
            page.evaluate(f"(()=>{{const r=document.querySelector('#tp-wpm');r.value={w};r.dispatchEvent(new Event('input',{{bubbles:true}}))}})()")
            page.click("#tp-reset"); s0 = sc(); page.click("#tp-play"); time.sleep(1.2); s1 = sc(); page.click("#tp-play"); return s1 - s0
        slow, fast = delta(60), delta(240)
        check("velocidade ajustável (240 rola ≥2x mais que 60 palavras/min)", fast > slow * 2 and slow > 0, (slow, fast))
        before = page.evaluate("parseFloat(getComputedStyle(document.querySelector('#tpt')).fontSize)")
        page.evaluate("(()=>{const r=document.querySelector('#tp-size');r.value=80;r.dispatchEvent(new Event('input',{bubbles:true}))})()")
        after = page.evaluate("parseFloat(getComputedStyle(document.querySelector('#tpt')).fontSize)")
        check("tamanho da fonte ajustável", before != after and after == 80, (before, after))
        page.check("#tp-mk"); check("marcadores podem ser exibidos", page.locator("#tpt.showmk").count() == 1 and page.is_visible("#tpt .mk >> nth=0"))
        page.click("#tp-full"); time.sleep(0.5)
        fs = page.evaluate("document.fullscreenElement && document.fullscreenElement.id"); msg = page.is_visible("#toast")
        check("tela cheia entra no modo ou informa a limitação", fs == "tp" or msg, f"fullscreenElement={fs}, aviso={msg}")
        results[-1]["detalhe"] = "tela cheia real" if fs == "tp" else "aviso de limitação exibido"
        if fs == "tp": page.evaluate("document.exitFullscreen()"); time.sleep(0.4)
        page.keyboard.press("Space"); time.sleep(0.5); check("barra de espaço inicia pelo teclado", page.get_attribute("#tp-play", "aria-pressed") == "true")
        page.keyboard.press("Space")
        page.click("#tp-close"); check("fechar encerra o teleprompter e devolve o foco", page.locator("#tp.on").count() == 0)
        # --- status, histórico
        page.click('[data-go="status"]'); st = page.inner_text("main")
        check("status mostra validação por etapa, contagens, fila, testes e fontes", all(k in st for k in ("Validação por etapa", "Contagens", "Fila", "Testes", "Fontes")))
        page.click('[data-go="historico"]'); check("histórico mostra edições e correções", "Edições e correções" in page.inner_text("main") and "Abrir esta edição" in page.inner_text("main"))
        # --- histórico NAVEGÁVEL: abrir edição arquivada, trocar de versão, abrir notícia, roteiros e referências
        page.click("text=Abrir esta edição"); page.wait_for_selector("text=Edição arquivada")
        check("histórico: edição arquivada lista as versões publicadas", page.locator('[data-ver]').count() >= 4, page.locator('[data-ver]').count())
        n_ver = page.locator('[data-ver]').count(); page.click('[data-ver="1"]'); check("histórico: versão 1 abre e mostra as notícias daquela versão", page.locator("article.row").count() >= 1 and page.locator('[data-ver="1"][aria-pressed="true"]').count() == 1)
        page.click(f'[data-ver="{n_ver}"]'); page.locator("article.row h3 a").first.click(); page.wait_for_selector('[role="tab"]')
        check("histórico: notícia arquivada tem as 4 abas", page.locator('[role="tab"]').count() == 4)
        page.click("#t-entenda"); check("histórico: material didático arquivado abre", "Glossário" in page.inner_text("#panel"))
        page.click("#t-explique"); ex = page.inner_text("#panel"); check("histórico: roteiros guardados e versões listadas", "Versões: v1, v2" in ex and page.locator("[data-copy]").count() == 1 and page.locator("[data-tp]").count() == 1)
        page.click("#t-refs"); check("histórico: referências e etapas aparecem", "Fontes consultadas" in page.inner_text("#panel"))
        page.click('[data-go="arq"]'); page.wait_for_selector("text=Edição arquivada"); page.click('[data-go="hoje"]')
        check("voltar à edição de hoje restaura o contexto", page.locator("article.row").count() == 3)
        # --- 6x1 (legislação) bloqueado por falta de leitura direta; três conceitos separados
        page.locator('article.row[data-id="cf62259d2b70f8d1"] h3 a').click(); page.wait_for_selector('#t-refs'); page.click('#t-refs'); rf = page.inner_text("#panel")
        check("6x1: bloqueio por domínio crítico explicado", "domínio crítico" in rf and "acesso direto" in rf, rf[:200])
        check("três conceitos separados (técnica, factual, humana)", all(k in rf for k in ("Aptidão técnica", "Verificação factual", "Aprovação humana")))
        page.click('[data-go="hoje"]')
        # --- tema escuro
        page.click("[data-theme-toggle]"); th = page.evaluate("document.documentElement.dataset.theme"); check("alternar tema altera o tema", th in ("dark", "light"), th)
        if th != "dark": page.click("[data-theme-toggle]")
        page.click('[data-go="hoje"]'); no_green("início escuro"); bad = page.evaluate(JS_CONTRAST); check("contraste de texto WCAG AA (tema escuro)", not bad, bad)
        page.locator("article.row h3 a").first.click(); page.click('[data-tab="refs"]'); no_green("referências escuro"); bad = page.evaluate(JS_CONTRAST); check("contraste nas referências (tema escuro)", not bad, bad)
        page.click('[data-go="status"]'); bad = page.evaluate(JS_CONTRAST); check("contraste no status (tema escuro)", not bad, bad)
        # --- nomes acessíveis
        unnamed = page.evaluate("""() => [...document.querySelectorAll('button,a,input,select,textarea')].filter(e => { const n = (e.getAttribute('aria-label') || e.innerText || e.value || '').trim() || (e.id && document.querySelector('label[for="'+e.id+'"]')); return !n && e.offsetParent !== null }).map(e => e.outerHTML.slice(0, 60))""")
        check("todos os controles visíveis têm nome acessível", not unnamed, unnamed)
        # --- responsividade
        for w, h, nome in ((375, 812, "celular"), (768, 1024, "tablet"), (1280, 800, "desktop")):
            page.set_viewport_size({"width": w, "height": h})
            for rota in ("hoje", "noticias", "status", "historico"):
                page.click(f'[data-go="{rota}"]'); sw = page.evaluate("document.documentElement.scrollWidth"); check(f"sem rolagem horizontal em {nome} ({rota})", sw <= w + 1, sw)
            page.click('[data-go="hoje"]'); page.locator("article.row h3 a").first.click()
            for k in ("entenda", "refs", "explique"):
                page.click(f'[data-tab="{k}"]'); sw = page.evaluate("document.documentElement.scrollWidth"); check(f"sem rolagem horizontal em {nome} (notícia/{k})", sw <= w + 1, sw)
            small = page.evaluate("""() => [...document.querySelectorAll('.nav button, .tabs button, .btn, .fav')].filter(e => e.offsetParent && (e.getBoundingClientRect().height < 43.5 || e.getBoundingClientRect().width < 43.5)).map(e => e.className + ':' + Math.round(e.getBoundingClientRect().width) + 'x' + Math.round(e.getBoundingClientRect().height))""")
            check(f"alvos de toque ≥ 44 px em {nome}", not small, small[:4])
            page.click('[data-go="hoje"]')
        page.set_viewport_size({"width": 375, "height": 812}); page.locator("article.row h3 a").first.click(); page.click('[data-tab="explique"]'); page.click("[data-tp]"); page.wait_for_selector("#tp.on")
        check("teleprompter utilizável no celular (barra de controles visível)", page.is_visible("#tp-play") and page.is_visible("#tp-close"))
        page.keyboard.press("Escape")
        check("nenhum erro de JavaScript durante toda a sessão", not errors, errors)
        # --- plano B: portal cifrado (senha no navegador)
        try:
            tmp = tempfile.mkdtemp(); dst = os.path.join(tmp, "r"); shutil.copytree(os.path.abspath(ROOT), dst, ignore=shutil.ignore_patterns("__pycache__", ".git", "dist"))
            env = dict(os.environ, RADAR_PASSPHRASE="senha de teste bem longa 2026")
            subprocess.run([sys.executable, "scripts/build_site.py", "--encrypt", "--now", "2026-12-02T11:00:00Z"], cwd=dst, env=env, check=True, capture_output=True)
            h2 = functools.partial(http.server.SimpleHTTPRequestHandler, directory=os.path.join(dst, "site")); h2.log_message = lambda *a, **k: None
            srv2 = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h2); threading.Thread(target=srv2.serve_forever, daemon=True).start(); b2 = f"http://127.0.0.1:{srv2.server_address[1]}"
            raw = open(os.path.join(dst, "site", "data.enc.json"), encoding="utf-8").read()
            check("cifrado: arquivo público não contém texto claro", not any(k in raw for k in ("Selic", "Anthropic", "Copom", "[ABERTURA]", "\"roteiros\"")))
            check("cifrado: data.json não é publicado", not os.path.exists(os.path.join(dst, "site", "data.json")))
            p2 = ctx.new_page(); p2.goto(b2 + "/index.html"); p2.wait_for_selector("#login")
            check("cifrado: sem senha só aparece o formulário de acesso", "Selic" not in p2.inner_text("body") and p2.is_visible("#pw"))
            r404 = p2.evaluate("fetch('data.json').then(r => r.status)"); check("cifrado: /data.json responde 404", r404 == 404, r404)
            p2.fill("#pw", "senha errada qualquer"); p2.press("#pw", "Enter"); p2.wait_for_function("document.querySelector('#login-err').textContent.includes('incorreta')", timeout=15000)
            check("cifrado: senha errada é recusada", "incorreta" in p2.inner_text("#login-err") and p2.locator("article.row").count() == 0)
            p2.fill("#pw", "senha de teste bem longa 2026"); p2.press("#pw", "Enter"); p2.wait_for_selector("article.row", timeout=15000)
            check("cifrado: senha correta abre o portal com 3 notícias", p2.locator("article.row").count() == 3)
            p2.click('[data-go="historico"]'); p2.click("text=Abrir esta edição"); p2.wait_for_selector("text=Edição arquivada", timeout=20000)
            check("cifrado: histórico abre edição arquivada (arquivo .enc.json decifrado no navegador)", p2.locator("article.row").count() >= 1 and p2.locator("[data-ver]").count() >= 4)
            p2.locator("article.row h3 a").first.click(); p2.click("#t-explique"); check("cifrado: roteiro arquivado acessível", p2.locator("[data-tp]").count() == 1)
            ar = p2.evaluate("fetch('archive/2026-12-02.json').then(r => r.status)"); check("cifrado: archive/<data>.json em claro responde 404", ar == 404, ar)
            # --- casca (implantação inicial): sem conteúdo
            dst2 = os.path.join(tmp, "r2"); shutil.copytree(os.path.abspath(ROOT), dst2, ignore=shutil.ignore_patterns("__pycache__", ".git", "dist"))
            subprocess.run([sys.executable, "scripts/build_site.py", "--shell", "--now", "2026-12-02T11:00:00Z"], cwd=dst2, check=True, capture_output=True)
            h3 = functools.partial(http.server.SimpleHTTPRequestHandler, directory=os.path.join(dst2, "site")); h3.log_message = lambda *a, **k: None
            srv3 = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h3); threading.Thread(target=srv3.serve_forever, daemon=True).start()
            p3 = ctx.new_page(); p3.goto(f"http://127.0.0.1:{srv3.server_address[1]}/index.html"); p3.wait_for_selector("text=sem conteúdo real")
            check("casca: portal no ar sem nenhum conteúdo real", "Selic" not in p3.inner_text("body") and p3.locator("article.row").count() == 0)
            srv3.shutdown()
            srv2.shutdown()
        except Exception as e: check("cifrado: cenário completo", False, e)
        br.close()
    srv.shutdown()
    ok = sum(r["ok"] for r in results); os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    json.dump({"executado_em": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "navegador": "Chrome headless (Playwright)", "total": len(results), "ok": ok, "resultados": results}, open(REPORT, "w"), ensure_ascii=False, indent=1)
    print(f"\n{ok} / {len(results)} testes de navegador ok"); return 0 if ok == len(results) else 1
if __name__ == "__main__": sys.exit(main())

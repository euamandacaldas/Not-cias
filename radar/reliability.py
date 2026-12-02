"""Motor de confiabilidade: separa validação estrutural, de fontes, factual, revisão editorial e aprovação para gravação.
Nada aqui declara confiança por conta própria: o estado de cada afirmação é CALCULADO a partir das evidências registradas."""
import glob, hashlib, json, os, re
from . import lib

ACESSO = {"nao_acessada": 0, "so_snippet": 1, "resumo_ferramenta": 2, "parcial": 3, "integral": 4}
ACESSO_PT = {"integral": "consultada integralmente", "parcial": "consultada parcialmente", "resumo_ferramenta": "lida por resumo de ferramenta",
             "so_snippet": "só trecho de busca", "nao_acessada": "não acessada"}
def _cfg():
    p = os.path.join(os.path.dirname(__file__), "..", "config", "reliability.json")
    return lib.read_json(p, {}) if os.path.exists(p) else {}
_C = _cfg()
MIN_PRIMARY = ACESSO[_C.get("min_access_primary", "resumo_ferramenta")]
MIN_CORROB = ACESSO[_C.get("min_access_corroboration", "resumo_ferramenta")]
MIN_CRITICO = ACESSO[_C.get("min_access_critico", "parcial")]
DOMINIOS_CRITICOS = set(_C.get("dominios_criticos", ["legislacao", "saude", "ciencia"]))
CATS_CRITICAS = _C.get("categorias_criticas", {"saude": "saude"})
EDITORIAL_MARCAS = ["[ABERTURA]", "[CONTEXTO", "[RESSALVAS]", "[CONCLUSÃO]"]

def _norm(t): return re.sub(r"\s+", " ", t).strip().casefold()

def dominios_criticos(inf):
    """Domínios críticos do item: declarados no informe ou implícitos pela categoria."""
    ds = set(inf.get("sensitive_domains", [])) | ({CATS_CRITICAS[inf["category"]]} if inf.get("category") in CATS_CRITICAS else set())
    return ds & DOMINIOS_CRITICOS

def evidencia_direta(d, src, trecho=None):
    """Acesso direto comprovado: nível >= parcial E arquivo de evidência existente com SHA-256 igual ao registrado
    (e, se houver trecho, o trecho literal presente no arquivo). Retorna (ok, motivo)."""
    if ACESSO[src["acesso"]] < MIN_CRITICO: return False, f"fonte {src['id']} com acesso '{src['acesso']}' (exige {_C.get('min_access_critico', 'parcial')} ou melhor)"
    ev = src.get("evidencia")
    if not ev: return False, f"fonte {src['id']} sem arquivo de evidência (rode scripts/fetch_evidence.py no GitHub Actions)"
    p = os.path.join(d, ev["arquivo"])
    if os.path.commonpath([os.path.abspath(d), os.path.abspath(p)]) != os.path.abspath(d): return False, "caminho de evidência fora do material"
    if not os.path.exists(p): return False, f"arquivo de evidência ausente: {ev['arquivo']}"
    raw = open(p, "rb").read()
    if hashlib.sha256(raw).hexdigest() != ev["sha256"]: return False, f"SHA-256 de {ev['arquivo']} não confere"
    if trecho and _norm(trecho) not in _norm(raw.decode("utf-8", "ignore")): return False, f"trecho citado não consta em {ev['arquivo']}"
    return True, ""

def claim_state(claim, srcs, critico=False, d=None):
    """confirmada_primaria | corroborada | divergente | nao_confirmada | pendente_acesso_direto | nao_aplicavel.
    Em domínio crítico, afirmação ESSENCIAL só é confirmada com fonte primária de acesso direto e evidência verificável."""
    if claim["label"] != "fato":
        return "nao_aplicavel"
    ev = claim["evidence"]
    ok = lambda e, minimo: e["source_id"] in srcs and ACESSO[srcs[e["source_id"]]["acesso"]] >= minimo
    apoia = [e for e in ev if e["support"] == "apoia" and ok(e, 1)]
    contra = [e for e in ev if e["support"] == "contradiz" and ok(e, 1)]
    primaria = [e for e in apoia if srcs[e["source_id"]]["tipo"] == "primaria" and ACESSO[srcs[e["source_id"]]["acesso"]] >= MIN_PRIMARY]
    exige_direto = critico and claim.get("essential")
    if exige_direto:
        direta = [e for e in primaria if d and evidencia_direta(d, srcs[e["source_id"]], e.get("trecho"))[0] and e.get("trecho")]
        if contra and any(srcs[e["source_id"]]["tipo"] == "primaria" for e in contra): return "divergente"
        if direta: return "confirmada_primaria"
        return "divergente" if contra and not primaria else "pendente_acesso_direto"
    if contra:
        # divergência só se resolve com fonte PRIMÁRIA acessada que apoie a versão adotada
        contra_primaria = [e for e in contra if srcs[e["source_id"]]["tipo"] == "primaria"]
        return "confirmada_primaria" if primaria and not contra_primaria else "divergente"
    if primaria:
        return "confirmada_primaria"
    independentes = {srcs[e["source_id"]]["origem"] for e in apoia}
    if len(independentes) >= 2 and any(ACESSO[srcs[e["source_id"]]["acesso"]] >= MIN_CORROB or srcs[e["source_id"]]["tipo"] == "primaria" for e in apoia):
        return "corroborada"
    return "nao_confirmada"

def aprovacao_humana(d, ver):
    """Aprovação humana é um ato separado e registrado (aprovacao.json, criado só por scripts/approve.py ou por você no GitHub).
    Vale apenas para a versão de roteiro aprovada; branches claude/* não podem escrevê-la."""
    a = lib.read_json(f"{d}/aprovacao.json", None)
    if not a: return {"estado": "pendente", "detalhe": "aguardando sua aprovação"}
    if a.get("roteiro") != ver: return {"estado": "desatualizada", "detalhe": f"aprovação era do roteiro {a.get('roteiro')}; o atual é {ver}"}
    return {"estado": "aprovada", "por": a.get("aprovado_por"), "em": a.get("aprovado_em"), "detalhe": "aprovada por " + str(a.get("aprovado_por"))}

def latest_roteiro(d):
    rs = sorted(glob.glob(f"{d}/roteiro.v*.md"), key=lambda p: int(re.search(r"roteiro\.v(\d+)\.md", p).group(1)))
    return (os.path.basename(rs[-1])[8:-3], open(rs[-1], encoding="utf-8").read()) if rs else (None, "")

def evaluate(d):
    """Retorna dict com as cinco etapas. Não grava nada."""
    inf = lib.read_json(f"{d}/informe.json"); chk = lib.read_json(f"{d}/checagem.json")
    ent = open(f"{d}/entenda.md", encoding="utf-8").read(); ver, rt = latest_roteiro(d)
    out = {"id": os.path.basename(d), "roteiro": ver}
    # 1. estrutural
    e1 = lib.validate(inf, lib.load_schema("informe")) + lib.validate(chk, lib.load_schema("checagem"))
    out["estrutural"] = {"ok": not e1, "erros": e1}
    srcs = {s["id"]: s for s in chk.get("sources", [])}
    crit = dominios_criticos(inf); out["dominios_criticos"] = sorted(crit)
    # 2. fontes
    e2 = []; urls = {lib.canonical_url(s["url"]) for s in inf.get("sources", [])}
    for s in chk.get("sources", []):
        if lib.canonical_url(s["url"]) not in urls: e2.append(f"fonte {s['id']} não consta nas fontes do informe")
    for c in chk.get("claims", []):
        for e in c["evidence"]:
            if e["source_id"] not in srcs: e2.append(f"{c['id']}: evidência cita fonte inexistente {e['source_id']}")
        if c["label"] == "fato" and not c["evidence"]: e2.append(f"{c['id']}: fato sem evidência")
    for name, txt in (("entenda", ent), ("roteiro", rt)):
        bad = lib.unknown_urls(txt, [s["url"] for s in inf.get("sources", [])])
        if bad: e2.append(f"{name}: links fora das fontes do item: {bad}")
    if not any(s["tipo"] == "primaria" and ACESSO[s["acesso"]] >= MIN_PRIMARY for s in srcs.values()): e2.append("nenhuma fonte primária acessada no nível exigido")
    out["fontes"] = {"ok": not e2, "erros": e2, "primarias_acessadas": sum(1 for s in srcs.values() if s["tipo"] == "primaria" and ACESSO[s["acesso"]] >= MIN_PRIMARY), "total": len(srcs)}
    # 3. factual
    e3 = []; estados = {}
    for c in chk.get("claims", []):
        st = claim_state(c, srcs, bool(crit), d); estados[c["id"]] = st
        if c["status"] != st: e3.append(f"{c['id']}: status declarado '{c['status']}' difere do calculado '{st}'")
        if c["essential"] and c["label"] == "fato" and st not in ("confirmada_primaria", "corroborada"):
            if st == "pendente_acesso_direto":
                motivos_dir = sorted({m for e in c["evidence"] if e["support"] == "apoia" and e["source_id"] in srcs for m in [evidencia_direta(d, srcs[e["source_id"]], e.get("trecho"))[1] or ("evidência sem trecho literal" if not e.get("trecho") else "")] if m})
                e3.append(f"afirmação essencial {c['id']} em domínio crítico ({', '.join(sorted(crit))}) sem acesso direto à fonte oficial: " + ("; ".join(motivos_dir) or "sem fonte primária de apoio"))
            else: e3.append(f"afirmação essencial {c['id']} sem sustentação ({st})")
        if c["essential"] and c["label"] != "fato": e3.append(f"{c['id']}: afirmação essencial deve ser fato verificável")
    ess = [c for c in chk.get("claims", []) if c["essential"]]
    if not ess: e3.append("nenhuma afirmação essencial registrada")
    out["factual"] = {"ok": not e3, "erros": e3, "estados": estados, "essenciais": len(ess),
                      "confirmadas_primaria": sum(estados[c["id"]] == "confirmada_primaria" for c in ess), "corroboradas": sum(estados[c["id"]] == "corroborada" for c in ess)}
    # 4. revisão editorial (verificações automáticas, registradas; avaliação humana é externa e não bloqueia)
    e4 = []; words = len(re.sub(r"\[[^\]]+\]|\*\*[^*]+\*\*", "", rt).split())
    for m in EDITORIAL_MARCAS:
        if m not in rt: e4.append(f"roteiro sem marcador {m}")
    if not 250 <= words <= 800: e4.append(f"roteiro com {words} palavras, fora de 250–800")
    if re.search(r"confer[eê]ncia factual|checagem", rt, re.I): e4.append("conferência factual dentro do texto de gravação")
    if inf.get("conflict_notice") and "[AVISO DE TRANSPARÊNCIA]" not in rt: e4.append("aviso de conflito de interesse ausente do roteiro")
    for s in ("Glossário", "Perguntas frequentes", "Equívocos comuns", "O que ainda não sabemos", "Referências complementares"):
        if s not in ent: e4.append(f"entenda sem seção '{s}'")
    for c in ess:
        if not any(k in ent + rt + json.dumps(inf, ensure_ascii=False) for k in c.get("keys", [])) and c.get("keys"): e4.append(f"{c['id']}: expressão-chave não aparece no material")
    out["editorial"] = {"ok": not e4, "erros": e4, "palavras_roteiro": words, "palavras_entenda": len(ent.split())}
    out["aprovacao_humana"] = aprovacao_humana(d, ver); out["editorial"]["revisao_humana"] = out["aprovacao_humana"]["detalhe"]
    # 5. aprovação para gravação
    motivos = [f"{k}: {x}" for k in ("estrutural", "fontes", "factual", "editorial") for x in out[k]["erros"]]
    if chk.get("validated_roteiro") != ver: motivos.append(f"revalidação pendente: checagem valida {chk.get('validated_roteiro')}, roteiro atual é {ver}")
    out["gravacao"] = {"estado": "apto" if not motivos else "bloqueado", "motivos": motivos}
    # três conceitos separados: aptidão técnica (estrutura, fontes, editorial), verificação factual e aprovação humana
    out["aptidao_tecnica"] = {"ok": all(out[k]["ok"] for k in ("estrutural", "fontes", "editorial")) and chk.get("validated_roteiro") == ver}
    pend = [k for k, v in estados.items() if v == "pendente_acesso_direto"]
    out["verificacao_factual"] = {"estado": "verificada" if out["factual"]["ok"] else ("divergente" if "divergente" in estados.values() else ("pendente_acesso_direto" if pend else "nao_verificada")), "pendentes_acesso_direto": pend}
    out["liberado_para_gravar"] = out["gravacao"]["estado"] == "apto" and out["aprovacao_humana"]["estado"] == "aprovada"
    # status geral derivado das evidências (nunca digitado à mão)
    if not out["factual"]["ok"]:
        out["status_item"] = "divergente" if "divergente" in estados.values() else "nao_verificada"
    elif out["factual"]["confirmadas_primaria"] == out["factual"]["essenciais"]: out["status_item"] = "fonte_oficial_primaria"
    else: out["status_item"] = "confirmada_2_ou_mais_fontes"
    return out

def revalidate(d, now, motivo="revalidação"):
    """Recalcula e registra no histórico da checagem; marca a versão de roteiro validada se tudo passar."""
    ev = evaluate(d); chk = lib.read_json(f"{d}/checagem.json"); inf = lib.read_json(f"{d}/informe.json")
    resumo = {k: ev[k]["ok"] for k in ("estrutural", "fontes", "factual", "editorial")}
    if ev["status_item"] != inf["verification"]["status"]:
        inf["verification"]["status"] = ev["status_item"]; lib.atomic_write(f"{d}/informe.json", inf)
    if chk["validated_roteiro"] != ev["roteiro"] and all(resumo.values()):
        chk["validated_roteiro"] = ev["roteiro"]
    chk["history"].append({"at": lib.iso(now), "event": motivo, "roteiro": ev["roteiro"], "etapas": resumo, "gravacao": ev["gravacao"]["estado"]})
    lib.atomic_write(f"{d}/checagem.json", chk); return evaluate(d)

def sync_status(d, now, motivo="sincronização de status"):
    """Recalcula o status de cada afirmação (nunca digitado) e revalida."""
    inf = lib.read_json(f"{d}/informe.json"); chk = lib.read_json(f"{d}/checagem.json"); srcs = {s["id"]: s for s in chk["sources"]}; crit = bool(dominios_criticos(inf))
    for c in chk["claims"]: c["status"] = claim_state(c, srcs, crit, d)
    lib.atomic_write(f"{d}/checagem.json", chk); return revalidate(d, now, motivo)

"""Núcleo do RADAR: utilidades, validação de esquema, deduplicação, fila, edições. Só biblioteca padrão."""
import datetime as dt, difflib, hashlib, json, os, re, tempfile, unicodedata
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

BRT = dt.timezone(dt.timedelta(hours=-3))  # America/Sao_Paulo sem horário de verão
TRACK = re.compile(r"^(utm_|fbclid|gclid|mc_|ref$|amp$|outputType$)", re.I)

def now_utc(): return dt.datetime.now(dt.timezone.utc)
def iso(t): return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def parse_iso(s): return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))

def canonical_url(u):
    p = urlsplit(u.strip())
    host = p.netloc.lower().removeprefix("www.")
    q = urlencode([(k, v) for k, v in parse_qsl(p.query) if not TRACK.match(k)])
    path = re.sub(r"/amp/?$", "", p.path).rstrip("/") or "/"
    return urlunsplit(("https", host, path, q, ""))

def norm_text(s):
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s)).strip()

def content_hash(title, excerpt=""): return hashlib.sha256(norm_text(title + " " + excerpt).encode()).hexdigest()[:20]
def item_id(url): return hashlib.sha1(canonical_url(url).encode()).hexdigest()[:16]

def read_json(path, default=None):
    if not os.path.exists(path): return default
    with open(path, encoding="utf-8") as f: return json.load(f)

def atomic_write(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path) or ".", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=True)
    os.replace(tmp, path)

# ---------- validação (subconjunto de JSON Schema: type, required, properties, items, enum, pattern, minLength, minItems)
TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "array": list, "object": dict, "null": type(None)}
def validate(obj, schema, path="$"):
    errs = []
    t = schema.get("type")
    if t:
        ts = t if isinstance(t, list) else [t]
        if not any(isinstance(obj, TYPES[x]) and not (x in ("integer", "number") and isinstance(obj, bool)) for x in ts):
            return [f"{path}: tipo {type(obj).__name__} != {t}"]
    if "enum" in schema and obj not in schema["enum"]: errs.append(f"{path}: valor fora de {schema['enum']}")
    if isinstance(obj, str):
        if len(obj) < schema.get("minLength", 0): errs.append(f"{path}: texto curto demais")
        if "pattern" in schema and not re.search(schema["pattern"], obj): errs.append(f"{path}: não casa com {schema['pattern']}")
    if isinstance(obj, list):
        if len(obj) < schema.get("minItems", 0): errs.append(f"{path}: poucos itens")
        for i, x in enumerate(obj):
            if "items" in schema: errs += validate(x, schema["items"], f"{path}[{i}]")
    if isinstance(obj, dict):
        for k in schema.get("required", []):
            if k not in obj: errs.append(f"{path}: falta '{k}'")
        for k, sub in schema.get("properties", {}).items():
            if k in obj: errs += validate(obj[k], sub, f"{path}.{k}")
    return errs

def load_schema(name, root="schemas"): return read_json(os.path.join(root, name + ".schema.json"))

# ---------- relevância
def score(item, cat_keywords, weights, source_ok=True, now=None):
    """S = soma ponderada (0-100). Fonte inválida zera (regra eliminatória)."""
    if not source_ok: return 0, {"eliminada": "fonte inválida"}
    text = norm_text(item["title"] + " " + item.get("excerpt", ""))
    hits = sum(1 for k in cat_keywords if norm_text(k) in text)
    a = min(100, 40 * hits) if hits else 10
    c = {"alta": 100, "media": 65, "baixa": 30}.get(item.get("reliability", "media"), 50)
    age_h = 9999
    if item.get("published_at") and now:
        age_h = max(0, (now - parse_iso(item["published_at"])).total_seconds() / 3600)
    t = 100 if age_h <= 24 else 70 if age_h <= 48 else 40 if age_h <= 168 else 10
    i = item.get("impact_hint", 50); n = item.get("novelty_hint", 60)
    parts = {"A": a, "I": i, "C": c, "T": t, "N": n}
    s = sum(weights[k] * v for k, v in parts.items())
    return round(s, 1), parts

def is_fresh(item, now, max_age_h=48, upcoming_days=14):
    """Gate de atualidade: recente, ou desdobramento marcado, ou evento futuro próximo."""
    if item.get("followup_of"): return True, "desdobramento"
    ev = item.get("upcoming_event_at")
    if ev and 0 <= (parse_iso(ev) - now).total_seconds() <= upcoming_days * 86400: return True, "evento futuro próximo"
    pa = item.get("published_at")
    if not pa: return False, "sem data de publicação"
    age = (now - parse_iso(pa)).total_seconds() / 3600
    return (age <= max_age_h, f"{age:.0f} h")

# ---------- deduplicação em 4 níveis
def _jacc(a, b):
    a, b = set(a.split()), set(b.split())
    return len(a & b) / len(a | b) if a | b else 0

def _same_event(a, b, jac=0.34, ov=0.6, min_shared=3):
    A, B = set(a.split()), set(b.split()); sh = len(A & B)
    return bool(A and B) and (sh / len(A | B) >= jac or (sh >= min_shared and sh / min(len(A), len(B)) >= ov))

def dedupe(items, sim=0.80, event_sim=0.34):
    """Retorna (únicos, duplicatas[{id,duplicate_of,level}], eventos{event_id:[ids]}).
    1 URL canônica, 2 hash, 3 similaridade de título, 4 agrupamento por acontecimento (não descarta)."""
    seen_url, seen_hash, kept, dups = {}, {}, [], []
    for it in items:
        cu, ch = canonical_url(it["url"]), content_hash(it["title"], it.get("excerpt", ""))
        it["canonical_url"], it["content_hash"], it["id"] = cu, ch, item_id(it["url"])
        if cu in seen_url: dups.append({"id": it["id"], "duplicate_of": seen_url[cu], "level": 1}); continue
        if ch in seen_hash: dups.append({"id": it["id"], "duplicate_of": seen_hash[ch], "level": 2}); continue
        nt = norm_text(it["title"])
        near = next((k for k in kept if difflib.SequenceMatcher(None, nt, norm_text(k["title"])).ratio() >= sim), None)
        if near: dups.append({"id": it["id"], "duplicate_of": near["id"], "level": 3}); continue
        seen_url[cu] = seen_hash[ch] = it["id"]; kept.append(it)
    events, assigned = {}, {}
    for it in kept:
        toks = norm_text(it["title"] + " " + it.get("event_hint", ""))
        for eid, members in events.items():
            if any(_same_event(toks, m[1], event_sim) and it.get("category") == m[2] for m in members):
                members.append((it["id"], toks, it.get("category"))); assigned[it["id"]] = eid; break
        else:
            eid = "ev-" + it["id"]; events[eid] = [(it["id"], toks, it.get("category"))]; assigned[it["id"]] = eid
    for it in kept: it["event_id"] = assigned[it["id"]]
    return kept, dups, {e: [m[0] for m in ms] for e, ms in events.items()}

# ---------- fila persistente com trava (lease), checkpoint e retentativas
STAGES = ["informe", "entenda_explique", "checagem"]  # lote 18h -> 23h -> 04h; o mesmo item atravessa as três etapas
class Queue:
    """Fila persistente. Estados: pendente, processando (com lease), concluido (só após a última etapa e validação), bloqueado
    (etapa final feita, mas material não aprovado pela validação), falhou, descartado. A etapa (stage) sobrevive a falhas e leases vencidos."""
    def __init__(self, path, lease_s=1800, max_attempts=3):
        self.path, self.lease_s, self.max_attempts = path, lease_s, max_attempts
        self.d = read_json(path, {"items": {}})
    def _save(self): atomic_write(self.path, self.d)  # checkpoint após cada operação
    def enqueue(self, item_id, priority, stage="informe", meta=None):
        v = self.d["items"].get(item_id)
        if v is not None:  # idempotente; completa metadados ausentes sem alterar estado
            if meta and "meta" not in v: v["meta"] = meta; self._save()
            return False
        self.d["items"][item_id] = {"state": "pendente", "priority": priority, "stage": stage, "attempts": 0, "lease_until": None, "error": None, "meta": meta or {}, "history": []}
        self._save(); return True
    def claim(self, n, now, stage=None):
        """Reivindica até n itens PENDENTES. Com stage, só daquela etapa (é assim que o lote das 23h pega os mesmos itens do lote das 18h).
        Sem stage, itens mais adiantados vêm primeiro (terminar o que foi começado antes de abrir item novo)."""
        for v in self.d["items"].values():  # recupera travas vencidas (execução interrompida); o rascunho e a etapa permanecem
            if v["state"] == "processando" and v["lease_until"] and parse_iso(v["lease_until"]) < now:
                v["state"], v["lease_until"] = ("falhou" if v["attempts"] >= self.max_attempts else "pendente"), None
        rank = lambda v: STAGES.index(v.get("stage", "informe")) if v.get("stage", "informe") in STAGES else 0
        todo = [(k, v) for k, v in self.d["items"].items() if v["state"] == "pendente" and (stage is None or v.get("stage", "informe") == stage)]
        todo = sorted(todo, key=lambda kv: (-rank(kv[1]), -kv[1]["priority"]))[:n]
        for k, v in todo:
            v["state"], v["attempts"] = "processando", v["attempts"] + 1
            v["lease_until"] = iso(now + dt.timedelta(seconds=self.lease_s))
        self._save(); return [k for k, _ in todo]
    def advance(self, k, to_stage, now=None):
        """Passa o MESMO item para a próxima etapa, só se estiver processando e sem pular etapas. Não conclui nada."""
        v = self.d["items"][k]; cur = v.get("stage", "informe")
        if v["state"] != "processando": raise ValueError(f"{k}: só avança item em processamento (estado {v['state']})")
        if to_stage not in STAGES or STAGES.index(to_stage) != STAGES.index(cur) + 1: raise ValueError(f"{k}: transição inválida {cur} -> {to_stage}")
        v.setdefault("history", []).append({"stage": cur, "done_at": iso(now or now_utc())})
        v.update(stage=to_stage, state="pendente", attempts=0, lease_until=None, error=None); self._save()
    def finish(self, k, apto, motivos=()):
        """Só a etapa final encerra o item: apto -> concluido; senão -> bloqueado (nunca 'concluido' com material incompleto)."""
        v = self.d["items"][k]
        if v.get("stage") != STAGES[-1] or v["state"] != "processando": raise ValueError(f"{k}: não pode encerrar na etapa {v.get('stage')} / estado {v['state']}")
        v.update(state="concluido" if apto else "bloqueado", lease_until=None, error=None if apto else "; ".join(motivos)[:300]); self._save()
    def complete(self, k):  # legado (testes originais); os scripts de produção usam apenas finish(), que exige etapa final
        v = self.d["items"][k]; v.update(state="concluido", lease_until=None, error=None); self._save()
    def reopen(self, k, stage):
        v = self.d["items"][k]
        if v["state"] not in ("bloqueado", "falhou"): raise ValueError(f"{k}: nada a reabrir")
        v.update(state="pendente", stage=stage, attempts=0, lease_until=None, error=None); self._save()
    def fail(self, k, err):
        v = self.d["items"][k]; v["error"], v["lease_until"] = str(err)[:300], None
        v["state"] = "falhou" if v["attempts"] >= self.max_attempts else "pendente"; self._save()
    def counts(self):
        c = {}
        for v in self.d["items"].values(): c[v["state"]] = c.get(v["state"], 0) + 1
        return c

def merge_queue(base, main, branch):
    """Mescla fila de um branch de lote com a do main sem perder o que o coletor enfileirou: o que o branch alterou em relação à base
    vence; o resto fica como está no main."""
    out = json.loads(json.dumps(main)); bi, mi, ri = base.get("items", {}), main.get("items", {}), branch.get("items", {})
    for k, v in ri.items():
        if k not in bi or v != bi[k]:
            if k in mi and k in bi and mi[k] != bi[k] and mi[k].get("state") == "descartado": continue
            out["items"][k] = v
    return out

# ---------- edições imutáveis e gate de publicação (servidor/CI, nunca front-end)
def edition_path(root, date, ver): return os.path.join(root, "editions", date, f"edition.v{ver}.json")
def latest_version(root, date):
    d = os.path.join(root, "editions", date)
    vs = [int(m.group(1)) for f in (os.listdir(d) if os.path.isdir(d) else []) if (m := re.match(r"edition\.v(\d+)\.json$", f))]
    return max(vs, default=0)
def save_edition(root, ed):
    p = edition_path(root, ed["date"], ed["version"])
    if os.path.exists(p): raise FileExistsError(f"edição publicada é imutável: {p}")
    atomic_write(p, ed); return p
def correct_edition(root, date, mutate, reason, now):
    ver = latest_version(root, date); prev = read_json(edition_path(root, date, ver))
    new = json.loads(json.dumps(prev)); mutate(new)
    new["version"] = ver + 1
    new["changelog"] = prev.get("changelog", []) + [{"version": ver + 1, "at": iso(now), "reason": reason}]
    save_edition(root, new); return new
def publishable(ed, now, publish_at_utc):
    if now < parse_iso(publish_at_utc): return False, "antes do horário de publicação"
    return True, "completa" if ed["status"] == "completa" else "parcial (status real exibido)"

# ---------- proteção contra links inventados e injeção: todo URL citado em material deve estar nas fontes do item
URL_RE = re.compile(r"https?://[^\s)\]>\"']+")
def unknown_urls(text, allowed):
    ok = {canonical_url(u) for u in allowed}
    return sorted({u for u in URL_RE.findall(text) if canonical_url(u.rstrip(".,;")) not in ok})

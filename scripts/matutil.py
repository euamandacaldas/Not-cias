"""Gravação de materiais (v2): status das afirmações é CALCULADO pelo motor de confiabilidade; roteiros são imutáveis por versão."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from radar import lib, reliability as rel

def save(i, informe, sources, claims, entenda, roteiro, version, now, motivo="criação", root="data/materials"):
    d = f"{root}/{i}"; os.makedirs(d, exist_ok=True)
    p = f"{d}/roteiro.v{version}.md"
    if os.path.exists(p): raise FileExistsError(f"{p} é imutável; grave a versão {version + 1}")
    srcs = {s["id"]: s for s in sources}
    for c in claims: c["status"] = rel.claim_state(c, srcs)
    old = lib.read_json(f"{d}/checagem.json", None)
    hist = (old or {}).get("history", [])
    chk = {"id": i, "schema_version": 2, "validated_roteiro": f"v{version - 1}" if old else "", "sources": sources, "claims": claims, "history": hist}
    informe["id"] = i
    informe.setdefault("verification", {"status": "nao_verificada"})
    lib.atomic_write(f"{d}/informe.json", informe); lib.atomic_write(f"{d}/checagem.json", chk)
    open(f"{d}/entenda.md", "w", encoding="utf-8").write(entenda.strip() + "\n")
    open(p, "w", encoding="utf-8").write(roteiro.strip() + "\n")
    chk["history"].append({"at": lib.iso(now), "event": motivo, "roteiro": f"v{version}"})
    lib.atomic_write(f"{d}/checagem.json", chk)
    return rel.sync_status(d, now, "revalidação após " + motivo)

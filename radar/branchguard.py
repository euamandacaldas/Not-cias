"""Fiscalização dos branches claude/*: roda SEMPRE a partir do main confiável (nunca do código do branch fiscalizado)."""
import fnmatch, subprocess
PERMITIDO = ["data/materials/*", "data/items/*", "data/raw/*", "state/queue.json", "state/ai_runs.json", "state/consumo.json"]
NEGADO = ["*/aprovacao.json", "*.py", "*.yml", "*.yaml", "*.sh", "*.html", "*.js", ".github/*", "scripts/*", "radar/*", "config/*", "schemas/*", "prompts/*", "tests/*", "site/*", "docs/*", "requirements.txt", ".gitignore"]
ADD_ONLY = ["data/items/*", "data/raw/*"]  # coletor é dono dos existentes: o lote só acrescenta arquivos novos
IMUTAVEL = ["data/materials/*/roteiro.v*.md", "data/materials/*/evidencias/*"]  # nunca alterados nem apagados depois de existirem no main
MAX_BYTES = 2_000_000
def _m(p, pats): return any(fnmatch.fnmatch(p, x) for x in pats)
def parse_raw(out):
    """Parse de `git diff --raw -z --no-renames`: [(modo_novo, status, caminho)]"""
    parts = out.split("\0"); res = []; i = 0
    while i < len(parts) - 1 and parts[i].startswith(":"):
        meta = parts[i].split(); res.append((meta[1], meta[4][0], parts[i + 1], meta[2] if len(meta) > 2 else "")); i += 2
    return res
def verificar(mudancas, existe_no_main):
    """mudancas: [(modo, status, caminho, ...)]. Retorna lista de problemas (vazia = aprovado)."""
    erros = []
    for m in mudancas:
        modo, st, p = m[0], m[1], m[2]
        if p.startswith("/") or ".." in p.split("/") or p.startswith(".git/"): erros.append(f"caminho suspeito: {p}"); continue
        if modo in ("120000", "160000"): erros.append(f"link simbólico/submódulo proibido: {p}"); continue
        if modo not in ("100644", "000000"): erros.append(f"modo de arquivo proibido ({modo}): {p}"); continue
        if _m(p, NEGADO) and not (p.startswith("data/materials/") and p.endswith((".json", ".md", ".txt")) and not p.endswith("aprovacao.json")):
            erros.append(f"fora da lista de conteúdo (negado): {p}"); continue
        if not p.endswith((".json", ".md", ".txt")): erros.append(f"extensão não permitida: {p}"); continue
        if not _m(p, PERMITIDO): erros.append(f"fora da lista de conteúdo: {p}"); continue
        if st == "D": erros.append(f"remoção não permitida: {p}"); continue
        if st not in ("A", "M"): erros.append(f"alteração não permitida ({st}): {p}"); continue
        if _m(p, ADD_ONLY) and st != "A": erros.append(f"arquivo existente de coleta não pode ser alterado: {p}")
        if _m(p, IMUTAVEL) and existe_no_main(p): erros.append(f"arquivo imutável já existe: {p}")
    return erros

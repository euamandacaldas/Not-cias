#!/usr/bin/env python3
"""Validação em cinco etapas (estrutural, fontes, factual, revisão editorial, aprovação para gravação).
Rascunhos de lotes em andamento (sem entenda/roteiro ainda) só têm seus arquivos presentes validados contra o esquema; nunca viram "aptos".
Saída 1 se alguma etapa estrutural/fontes falhar; com --exigir-apto, também se algum material completo estiver bloqueado."""
import glob, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from radar import lib, reliability as rel
NECESSARIOS = ("informe.json", "checagem.json", "entenda.md")
def main(argv):
    rc = 0; exigir = "--exigir-apto" in argv
    for d in sorted(glob.glob("data/materials/*")):
        if not os.path.isdir(d): continue
        nome = os.path.basename(d)
        if not os.path.exists(f"{d}/informe.json"): print(nome, "| sem informe.json: ignorado (não é material)"); continue
        if not all(os.path.exists(f"{d}/{f}") for f in NECESSARIOS) or not rel.latest_roteiro(d)[0]:
            erros = lib.validate(lib.read_json(f"{d}/informe.json"), lib.load_schema("informe")) + (lib.validate(lib.read_json(f"{d}/checagem.json"), lib.load_schema("checagem")) if os.path.exists(f"{d}/checagem.json") else [])
            print(nome, "| RASCUNHO (lote em andamento; ainda não é material pronto) | arquivos:", sorted(os.listdir(d)), "| erros de esquema:", erros or "nenhum"); rc |= bool(erros); continue
        ev = rel.evaluate(d); ok = ev["estrutural"]["ok"] and ev["fontes"]["ok"]
        print(nome, "roteiro", ev["roteiro"], "| estrutural", ev["estrutural"]["ok"], "| fontes", ev["fontes"]["ok"], "| factual", ev["factual"]["ok"],
              "| editorial", ev["editorial"]["ok"], "| gravação:", ev["gravacao"]["estado"], "| aprovação humana:", ev["aprovacao_humana"]["estado"], f"| roteiro={ev['editorial']['palavras_roteiro']} palavras, entenda={ev['editorial']['palavras_entenda']}")
        for m in ev["gravacao"]["motivos"]: print("   -", m[:240])
        rc |= (not ok) or (exigir and ev["gravacao"]["estado"] != "apto")
    return rc
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))

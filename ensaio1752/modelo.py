"""PROTÓTIPO. Modelo de mentira: obedece ao plano e responde em campos fixos."""
import json, os, subprocess, sys, time
plano = json.loads(sys.argv[1]); saida = sys.argv[2]; uso = sys.argv[3]
tentativa = int(os.environ.get("GITHUB_RUN_ATTEMPT", "1"))
def gasta(n): open(uso, "w").write(json.dumps({"tokens": n}))
print("modelo de mentira: plano", json.dumps(plano), flush=True)
gasta(100)
if plano.get("vaza"):
    print("erro: chave " + "sk-ant-" + "api03-" + "FALSA" * 8 + " recusada; outra " + "ghp_" + "F4LS4" * 8, flush=True)
if tentativa <= plano.get("mata", 0):          # a máquina morre de verdade
    print("matando o processo da máquina", flush=True)
    subprocess.run(["sudo", "pkill", "-9", "-f", "Runner.Worker"]); subprocess.run(["sudo", "pkill", "-9", "-f", "Runner.Listener"])
    time.sleep(600)
for i in range(int(plano.get("demora", 3))):
    time.sleep(1); gasta(100 + 10 * (i + 1))
for nome, texto in plano.get("arquivos", {}).items():
    os.makedirs(os.path.dirname(nome) or ".", exist_ok=True); open(nome, "w").write(texto)
json.dump({"resultado": plano.get("resultado", "ok"), "motivo": plano.get("motivo", ""),
           "tem_volta": plano.get("tem_volta", "sim"), "estrago": plano.get("estrago", "pequeno"),
           "tela_fora": bool(plano.get("tela_fora"))}, open(saida, "w"))

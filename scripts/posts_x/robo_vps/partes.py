import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from scripts.posts_x import fila, vps_partes

print(vps_partes.selo(vps_partes.ler(fila.PASTA, sys.argv[1])))

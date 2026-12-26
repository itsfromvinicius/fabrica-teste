import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from scripts.posts_x import vps_postar

print(vps_postar.main(sys.argv[1:]))

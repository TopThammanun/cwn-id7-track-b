import sys
from pathlib import Path

AI = Path(__file__).resolve().parents[1]
for p in (AI, AI / "train", AI / "eval", AI / "loadgen"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

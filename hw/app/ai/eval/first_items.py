#!/usr/bin/env python3
"""Step C1: print the first N hidden_eval items of ORDER (id and text), one text per line for the web's
`submit-text` box. Run on the rented box; copy only these N lines into the web (send nowhere else).

    python eval/first_items.py --n 10 > ~/hw/work/c1_items.txt
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

AI_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_DIR))
from common import hw  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hidden-dir", default=str(hw.HIDDEN_DIR))
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--with-ids", action="store_true", help="print 'id<TAB>text' instead of the text only")
    a = ap.parse_args(argv)
    order, texts = hw.load_hidden(Path(a.hidden_dir).expanduser())
    for i in order[:a.n]:
        t = " ".join((texts[i] or "").split())
        print(f"{i}\t{t}" if a.with_ids else t)
    return 0


if __name__ == "__main__":
    sys.exit(main())

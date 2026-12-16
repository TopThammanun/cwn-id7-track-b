#!/usr/bin/env python3
"""Offline checks of hw/app/ai (no GPU): py_compile of every .py, then the pytest suite.

    python tests/run_all.py            # needs pytest + aiohttp (pip install --user pytest aiohttp)
"""
import py_compile
import subprocess
import sys
from pathlib import Path

AI = Path(__file__).resolve().parents[1]


def main() -> int:
    files = sorted(p for p in AI.rglob("*.py") if "__pycache__" not in p.parts)
    for p in files:
        py_compile.compile(str(p), doraise=True)
    print(f"py_compile OK: {len(files)} files")
    try:
        import pytest  # noqa: F401
    except ImportError:
        print("pytest not installed: pip install --user pytest aiohttp")
        return 1
    return subprocess.call([sys.executable, "-m", "pytest", "-q", str(AI / "tests")], cwd=AI)


if __name__ == "__main__":
    sys.exit(main())

"""Identity, seed, ORDER, timestamps and paths shared by every phase script."""
from __future__ import annotations

import calendar
import csv
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

TAG = "hw-7b-rt7t0a"
NONCE = "rt7t0axiapsj"
EXAMINEE = "7b"
SEED = int(hashlib.sha256(NONCE.encode()).hexdigest()[:8], 16)
assert SEED == 2785623519, SEED

BASE_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
LORA_NAME = "triage"
SERVED = {"baseline": BASE_MODEL, "trained": LORA_NAME}
MAX_TOKENS = 256
UPSTREAMS = {"gpu0": "127.0.0.1:8001", "gpu1": "127.0.0.1:8002"}

HOME = Path(os.environ.get("HW_HOME", "~/hw")).expanduser()
RESULTS = Path(os.environ.get("HW_RESULTS", str(HOME / "results"))).expanduser()
WORK = Path(os.environ.get("HW_WORK", str(HOME / "work"))).expanduser()
HIDDEN_DIR = Path(os.environ.get("HW_HIDDEN", str(HOME / "hidden_eval"))).expanduser()
DATA_DIR = WORK / "data"
NGINX_URL = os.environ.get("HW_NGINX_URL", "http://127.0.0.1:8080")
KEY_FILE = Path(os.environ.get("HW_KEY_FILE", "~/.hw_api_key")).expanduser()


def order(ids):
    """README §ค่าที่ได้จาก nonce: ORDER = sorted(IDS, key=sha256(f"{NONCE}:{i}"))."""
    return sorted(ids, key=lambda i: hashlib.sha256(f"{NONCE}:{i}".encode()).hexdigest())


def utc_ms(t: float | None = None) -> str:
    """UTC ISO 8601 with milliseconds and Z, e.g. 2026-12-20T08:15:30.123Z (truncated to ms)."""
    dt = datetime.fromtimestamp(t if t is not None else datetime.now(timezone.utc).timestamp(), timezone.utc)
    return dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_utc_ms(s: str | None) -> int | None:
    """ISO string written by utc_ms -> integer epoch milliseconds (exact, no float rounding)."""
    if s is None:
        return None
    dt = datetime.strptime(s, "%Y-%m-%dT%H:%M:%S.%fZ")
    return calendar.timegm(dt.timetuple()) * 1000 + dt.microsecond // 1000


def sha256_text(s: str) -> str:
    """sha256 of the UTF-8 text after trimming leading/trailing whitespace (split.json rule)."""
    return hashlib.sha256(s.strip().encode("utf-8")).hexdigest()


def sha256_file(path, chunk=1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def read_manifest(hidden_dir: Path) -> list[dict]:
    with open(Path(hidden_dir) / "manifest.csv", encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f) if r.get("id")]


def load_hidden(hidden_dir: Path) -> tuple[list[str], dict[str, str | None]]:
    """(ORDER, texts) of hidden_eval/. A missing input file maps to None (still gets a result line)."""
    hidden_dir = Path(hidden_dir)
    ids = [r["id"].strip() for r in read_manifest(hidden_dir)]
    texts = {}
    for i in ids:
        p = hidden_dir / f"{i}.txt"
        texts[i] = p.read_text(encoding="utf-8").strip() if p.exists() else None
    return order(ids), texts


def read_api_key(key_file: Path | None = None) -> str:
    key = os.environ.get("AI_API_KEY", "").strip()
    if key:
        return key
    p = Path(key_file) if key_file else KEY_FILE
    if not p.exists():
        raise SystemExit(f"API key not found: set AI_API_KEY or create {p} (serve/cluster.sh key)")
    return p.read_text(encoding="utf-8").strip()


def write_json(path, obj) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def read_jsonl(path) -> list[dict]:
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out

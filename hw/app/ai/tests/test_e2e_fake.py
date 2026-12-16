"""End-to-end rehearsal of eval_hidden / eval_val / score_val / loadgen / failover / summary against
tests/fake_vllm.py (fake NGINX + 2 upstreams). Short level durations; whole module < ~1 minute."""
import hashlib
import json
import math
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

AI = Path(__file__).resolve().parents[1]
PY = sys.executable
KEY = "test-key"

ITEMS = {
    "a01": "[[REFUND:75:120]] I want my money back",
    "a02": "[[ORDER:59:40]] where is my parcel",
    "a03": "[[PAYMENT:90:10]] card declined",
    "a04": "[[BILLING:90:120]] refund please",
    "a05": "I need to change my shipping address",
    "a06": "how do I subscribe to the newsletter",
    "a07": "please cancel my order {{Order Number}}",
    "a08": "is it possible to talk with someone",
    "a09": "HTTP500 please fail",
    "a10": "BADJSON truncated output",
    "a11": "SLOW answer please",
}


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def run(args, env, timeout=180):
    r = subprocess.run([PY, *map(str, args)], cwd=AI, env=env, capture_output=True, text=True, timeout=timeout,
                       encoding="utf-8")
    return r


def access_log(path):
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        f = line.split("|")
        assert len(f) == 9 and f[8] == "hw-7b-rt7t0a", line
        out.setdefault(f[0], []).append({"msec": float(f[1]), "upstream": f[2], "status": f[5]})
    return out


def k7_check(rows, log, end_key):
    from common import hw
    n = 0
    for r in rows:
        if not r["request_id"]:
            continue
        hits = log.get(r["request_id"], [])
        assert len(hits) == 1, r
        assert hits[0]["upstream"] == r["x_upstream"], (r, hits)
        assert abs(hw.parse_utc_ms(r[end_key]) / 1000 - hits[0]["msec"]) <= 2.0
        n += 1
    return n


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    d = tmp_path_factory.mktemp("rehearsal")
    hidden = d / "hidden_eval"
    hidden.mkdir()
    with open(hidden / "manifest.csv", "w", encoding="utf-8", newline="") as f:
        f.write("id,sha256\n")
        for i, t in ITEMS.items():
            (hidden / f"{i}.txt").write_bytes(t.encode())
            f.write(f"{i},{hashlib.sha256(t.encode()).hexdigest()}\n")
    load = d / "hidden_load"                       # loadgen/failover: only well-behaved items
    load.mkdir()
    with open(load / "manifest.csv", "w", encoding="utf-8", newline="") as f:
        f.write("id,sha256\n")
        for i, t in ITEMS.items():
            if i in ("a09", "a10", "a11"):
                continue
            (load / f"{i}.txt").write_bytes(t.encode())
            f.write(f"{i},{hashlib.sha256(t.encode()).hexdigest()}\n")
    port = free_port()
    logs = {"access": d / "nginx_access.log", "error": d / "nginx_error.log"}
    proc = subprocess.Popen([PY, str(AI / "tests" / "fake_vllm.py"), "--port", str(port), "--key", KEY,
                             "--slots", "2", "--token-ms", "5", "--slow-s", "3", "--fail-timeout", "1.5",
                             "--access-log", str(logs["access"]), "--error-log", str(logs["error"])])
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            break
        except OSError:
            time.sleep(0.1)
    e = dict(os.environ, HW_HOME=str(d), HW_RESULTS=str(d / "results"), HW_WORK=str(d / "work"),
             HW_HIDDEN=str(hidden), HW_NGINX_URL=f"http://127.0.0.1:{port}", AI_API_KEY=KEY,
             PYTHONIOENCODING="utf-8")
    yield {"dir": d, "env": e, "port": port, "logs": logs, "results": d / "results", "hidden": hidden,
           "load": load}
    proc.terminate()
    proc.wait(timeout=10)


def test_eval_hidden_trained_and_baseline(env):
    from common import hw, parse
    import score_val
    r = run(["eval/eval_hidden.py", "--model", "trained", "--timeout-s", "1.5"], env["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    rows = hw.read_jsonl(env["results"] / "quality" / "predictions.jsonl")
    assert len(rows) == len(ITEMS) and {x["id"] for x in rows} == set(ITEMS)
    by = {x["id"]: x for x in rows}
    for x in rows:
        assert list(x)[:11] == ["tag", "id", "model", "served_model", "request_id", "x_upstream", "t_send",
                                "t_recv", "status", "raw", "answer"]
        assert x["tag"] == "hw-7b-rt7t0a" and x["model"] == "trained" and x["served_model"] == "triage"
        assert set(x["raw"]) == {"text", "logprobs", "completion_tokens"}
        assert score_val.recheck(x), x
    a = by["a01"]
    assert a["status"] == 200 and len(a["request_id"]) == 32 and int(a["request_id"], 16) >= 0
    assert a["answer"] == {"category": "REFUND", "intent": "check_refund_policy", "conf_pct": 75, "reply_len": 120}
    assert [t["token"] for t in a["raw"]["logprobs"]] == ["REF", "UND"]
    assert math.isclose(sum(t["logprob"] for t in a["raw"]["logprobs"]), math.log(0.755))
    assert by["a02"]["answer"]["conf_pct"] == 59 and by["a03"]["answer"]["reply_len"] == 10
    assert by["a04"]["answer"]["category"] == "BILLING"                      # kept as answered (R4 later)
    assert by["a09"]["status"] == 500 and by["a09"]["answer"] is None and by["a09"]["error"].startswith("http_500")
    assert by["a10"]["status"] == 200 and by["a10"]["answer"] is None and by["a10"]["error"].startswith("json_invalid")
    assert by["a11"]["status"] == 0 and by["a11"]["answer"] is None and by["a11"]["error"].startswith("timeout")
    assert by["a11"]["request_id"] is None
    log = access_log(env["logs"]["access"])
    assert k7_check(rows, log, "t_recv") == len(ITEMS) - 1
    assert {x["x_upstream"] for x in rows if x["x_upstream"]} == {"127.0.0.1:8001", "127.0.0.1:8002"}
    # baseline file, then a refused second run without --overwrite
    assert run(["eval/eval_hidden.py", "--model", "baseline", "--timeout-s", "1.5"], env["env"]).returncode == 0
    b = hw.read_jsonl(env["results"] / "quality" / "baseline_predictions.jsonl")
    assert len(b) == len(ITEMS) and all(x["model"] == "baseline" for x in b)
    assert b[0]["served_model"] == "Qwen/Qwen3-4B-Instruct-2507"
    assert run(["eval/eval_hidden.py", "--model", "baseline"], env["env"]).returncode != 0


def test_eval_val_and_score(env):
    from common import hw, prompt
    data = env["dir"] / "work" / "data"
    data.mkdir(parents=True, exist_ok=True)
    cats = list(prompt.CATEGORIES)
    rows = []
    for k in range(12):
        c = cats[k % 11]
        conf = 80 if k % 3 else 50
        rows.append({"id": str(18 + 10 * k), "row": 18 + 10 * k, "instruction": f"[[{c}:{conf}:30]] question {k}",
                     "category": c if k != 5 else "ORDER", "intent": prompt.CATEGORIES[c][0],
                     "reply": "r" * 30, "target": "{}"})
    with open(data / "val.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    r = run(["eval/eval_val.py"], env["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    vp = hw.read_jsonl(env["results"] / "train" / "val_predictions.jsonl")
    assert len(vp) == 24 and {x["model"] for x in vp} == {"baseline", "trained"}
    assert all(x["truth"]["category"] for x in vp) and all("truth" in x for x in vp)
    r = run(["eval/score_val.py", "--hidden"], env["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    s = json.loads((env["results"] / "train" / "val-summary.json").read_text(encoding="utf-8"))
    t = s["models"]["trained"]
    assert t["n"] == 12 and t["json_valid_pct"] == 100.0 and t["raw_answer_consistent"] is True
    # 11 right + 1 wrong (row 5 truth ORDER, answered cats[5]) -> recompute with metrics directly
    from common import metrics
    trows = [x for x in vp if x["model"] == "trained"]
    assert t["macro_f1_category"] == metrics.macro_f1_category([x["truth"]["category"] for x in trows],
                                                               [x["answer"] for x in trows])
    assert t["acc_intent"] == round(100 * 12 / 12, 1)
    assert s["hidden"]["predictions.jsonl"]["n"] == len(ITEMS)


def test_loadgen_levels_stop_rule_and_summary(env):
    from common import hw
    r = run(["loadgen/loadgen.py", "--config", "c3", "--levels", "1,2,4,8,16,32", "--warmup-s", "1",
             "--measure-s", "3", "--pause-s", "0.2", "--slo-ttft-ms", "100", "--timeout-s", "10",
             "--users-per-proc", "8", "--procs", "2", "--hidden-dir", env["load"]], env["env"], timeout=240)
    assert r.returncode == 0, r.stdout + r.stderr
    raw = hw.read_jsonl(env["results"] / "serving" / "loadgen_raw.jsonl")
    keys = ["tag", "config", "n", "run", "user", "item_id", "level_start", "request_id", "x_upstream", "status",
            "t_start", "t_first", "t_end", "completion_tokens", "stream_broken", "error"]
    assert all(list(x) == keys for x in raw)
    levels = sorted({x["n"] for x in raw})
    assert levels[:3] == [1, 2, 4] and 32 not in levels, (levels, r.stdout)   # stopped after 2 misses
    assert all(x["error"] is None for x in raw if x["n"] <= 4), [x for x in raw if x["error"]][:3]
    # user u, request j -> ORDER[(u + j) % len(ORDER)]
    order, _ = hw.load_hidden(env["load"])
    lv = sorted((x for x in raw if x["n"] == 4), key=lambda x: (x["user"], x["t_start"]))
    for u in range(4):
        mine = [x for x in lv if x["user"] == u]
        assert [x["item_id"] for x in mine] == [order[(u + j) % len(order)] for j in range(len(mine))]
    assert all(len({x["level_start"] for x in raw if x["n"] == n}) == 1 for n in levels)
    log = access_log(env["logs"]["access"])
    assert k7_check(raw, log, "t_end") == len([x for x in raw if x["request_id"]])
    r = run(["loadgen/summary.py", "--warmup-s", "1", "--measure-s", "3", "--slo-ttft-ms", "100"], env["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    s = json.loads((env["results"] / "serving" / "summary.json").read_text())
    c3 = s["c3"]
    passes = [lv["pass"] for lv in c3["levels"]]
    assert passes[-2:] == [False, False] and c3["capacity"] == max(lv["n"] for lv in c3["levels"] if lv["pass"])
    assert c3["capacity"] >= 4
    for lv in c3["levels"]:
        assert lv["requests"] > 0 and lv["run"] == 1


def test_failover_rehearsal(env):
    from common import hw
    base = f"http://127.0.0.1:{env['port']}/_ctl"
    kill = f'"{PY}" -c "import urllib.request as u; u.urlopen(u.Request(\'{base}/kill?up=8002\', method=\'POST\'))"'
    revive = f'"{PY}" -c "import urllib.request as u; u.urlopen(u.Request(\'{base}/revive?up=8002\', method=\'POST\'))"'
    r = run(["loadgen/failover.py", "--n-users", "4", "--duration-s", "6", "--stop-at-s", "2",
             "--fo-windows", "2,3,6", "--stop-cmd", kill, "--restart-cmd", revive, "--timeout-s", "10",
             "--procs", "1", "--hidden-dir", env["load"]], env["env"], timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    tl = json.loads((env["results"] / "serving" / "failover_timeline.json").read_text())
    assert set(tl) >= {"tag", "t0_utc", "stop_utc", "restart_utc", "stopped_upstreams", "n_users"}
    assert tl["stopped_upstreams"] == ["127.0.0.1:8002"] and tl["n_users"] == 4 and tl["stop_rc"] == 0
    t0, stop, rst = (hw.parse_utc_ms(tl[k]) for k in ("t0_utc", "stop_utc", "restart_utc"))
    assert 1900 <= stop - t0 <= 2600 and 5900 <= rst - t0 <= 6800
    raw = [x for x in hw.read_jsonl(env["results"] / "serving" / "loadgen_raw.jsonl") if x["config"] == "failover"]
    assert raw and all(x["level_start"] == tl["t0_utc"] and x["n"] == 4 for x in raw)
    assert any("," in (x["x_upstream"] or "") for x in raw)                     # NGINX-style retry 8002 -> 8001
    r = run(["loadgen/summary.py", "--warmup-s", "1", "--measure-s", "3", "--slo-ttft-ms", "100",
             "--fo-windows", "2,3,6"], env["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    fo = json.loads((env["results"] / "serving" / "summary.json").read_text())["failover"]
    assert fo["errors_3_6"] == 0 and fo["pass"] is True, fo
    assert fo["stream_broken_2_3"] >= 1 and fo["errors_2_3"] >= fo["stream_broken_2_3"], fo
    assert fo["errors_0_2"] == 0, fo
    err = Path(env["logs"]["error"]).read_text()
    assert "connect() failed" in err and "127.0.0.1:8002" in err
    log = access_log(env["logs"]["access"])
    assert k7_check(raw, log, "t_end") == len([x for x in raw if x["request_id"]])

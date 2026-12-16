from common import hw
import summary as S

T0 = 1798000000.0


def row(config="c1", n=1, run=1, start=11.0, ttft=0.2, dur=2.0, ct=50, err=None, status=200, broken=False,
        level_start=T0, first=True):
    ts = level_start + start
    return {"tag": hw.TAG, "config": config, "n": n, "run": run, "user": 0, "item_id": "a",
            "level_start": hw.utc_ms(level_start), "request_id": "r", "x_upstream": "127.0.0.1:8001",
            "status": status, "t_start": hw.utc_ms(ts), "t_first": hw.utc_ms(ts + ttft) if first else None,
            "t_end": hw.utc_ms(ts + ttft + dur), "completion_tokens": ct, "stream_broken": broken, "error": err}


def test_nearest_rank_readme_example():
    xs = list(range(1, 21))                       # 20 values
    assert S.nearest_rank(xs, 0.95) == 19          # ceil(0.95*20) = 19th
    assert S.nearest_rank(xs, 0.05) == 1           # ceil(0.05*20) = 1st
    assert S.nearest_rank([5, 1, 3], 0.95) == 5
    assert S.nearest_rank(list(range(100)), 0.95) == 94
    assert S.nearest_rank([], 0.5) is None


def test_level_window_and_metrics():
    rows = [row(start=9.999), row(start=70.0), row(start=70.5)]        # outside the window
    rows += [row(start=10.0 + k * 0.5, ttft=0.1 + k * 0.01, dur=3.0, ct=61) for k in range(100)]
    rows += [row(start=69.9, dur=30.0, ct=31)]                         # starts inside, ends long after: counted
    st = S.level_stats(rows)
    assert st["requests"] == 101 and st["errors"] == 0
    assert st["ttft_p95_ms"] in (1039.0, 1040.0)                       # 100..1090 ms, 96th of 101 = k 94 (ms cut)
    assert st["throughput_rps"] == round(101 / 60, 4)
    assert st["tokens_per_s"] == round((100 * 61 + 31) / 60, 2)
    # speeds: 100 x (61-1)/3.0 s ~ 20 tok/s and 1 x (31-1)/30 s = 1 tok/s -> p5 = 6th smallest ~ 20
    assert abs(st["speed_p5_tps"] - 20.0) < 0.05
    assert st["pass"] is True


def test_errors_and_error_rate_boundary():
    ok = [row(start=10 + k * 0.1) for k in range(99)]
    one_err = ok + [row(start=40, err="http_502", status=502)]
    st = S.level_stats(one_err)
    assert st["requests"] == 100 and st["errors"] == 1 and st["error_rate_pct"] == 1.0
    assert st["pass"] is False                                          # 1 % is not < 1 %
    ok2 = [row(start=10 + k * 0.1) for k in range(199)] + [row(start=50, broken=True, err="stream_broken: x")]
    st2 = S.level_stats(ok2)
    assert st2["errors"] == 1 and st2["error_rate_pct"] == 0.5 and st2["pass"] is True
    # completion_tokens < 2 and missing t_first are errors even without an error string
    st3 = S.level_stats([row(start=20, ct=1), row(start=21, first=False), row(start=22)])
    assert st3["errors"] == 2


def test_capacity_first_run_and_stop_shape():
    rows = []
    for n, ttft in ((1, 0.1), (2, 0.5), (4, 2.5), (8, 1.0), (16, 3.0), (32, 5.0)):
        ls = T0 + n * 1000
        rows += [row(n=n, start=10 + k, ttft=ttft, level_start=ls) for k in range(30)]
    rows += [row(n=2, run=2, start=10 + k, ttft=9.0, level_start=T0 + 99999) for k in range(30)]  # ignored
    s = S.config_summary(rows, "c1")
    assert [lv["n"] for lv in s["levels"]] == [1, 2, 4, 8, 16, 32]
    assert [lv["pass"] for lv in s["levels"]] == [True, True, False, True, False, False]
    assert s["capacity"] == 8                                             # largest passing n
    assert s["levels"][1]["run"] == 1 and s["later_runs_ignored"] == [{"n": 2, "run": 2}]
    assert S.config_summary(rows, "c2") is None


def test_failover_windows_inflight_rule():
    t0 = T0
    stop = t0 + 30.2
    rows = [
        row("failover", 4, start=5, level_start=t0),                                  # [0,30) ok
        row("failover", 4, start=10, level_start=t0, err="http_502", status=502),     # [0,30) error
        row("failover", 4, start=29.0, dur=5.0, level_start=t0, broken=True,
            err="stream_broken: ClientPayloadError"),                                 # open at stop -> [30,40)
        row("failover", 4, start=29.5, ttft=0.1, dur=0.2, level_start=t0),             # ended before stop
        row("failover", 4, start=31, level_start=t0, err="timeout_60s", status=0),    # [30,40)
        row("failover", 4, start=39.999, level_start=t0),                             # [30,40)
        row("failover", 4, start=40.0, level_start=t0),                               # [40,90)
        row("failover", 4, start=89.9, level_start=t0),                               # [40,90)
        row("failover", 4, start=90.0, level_start=t0, err="x"),                      # outside
    ]
    w = S.failover_windows(rows, hw.utc_ms(t0), hw.utc_ms(stop))
    assert w["requests"] == {"0_30": 3, "30_40": 3, "40_90": 2}
    assert w["errors"] == {"0_30": 1, "30_40": 2, "40_90": 0}
    assert w["stream_broken"] == {"0_30": 0, "30_40": 1, "40_90": 0}
    fs = S.failover_summary(rows, {"t0_utc": hw.utc_ms(t0), "stop_utc": hw.utc_ms(stop), "n_users": 4})
    assert fs["errors_0_30"] == 1 and fs["errors_30_40"] == 2 and fs["errors_40_90"] == 0
    assert fs["stream_broken_30_40"] == 1 and fs["pass"] is True and fs["n_users"] == 4
    rows.append(row("failover", 4, start=50, level_start=t0, err="http_502", status=502))
    assert S.failover_summary(rows, {"t0_utc": hw.utc_ms(t0), "stop_utc": hw.utc_ms(stop)})["pass"] is False


def test_build_summary_keys():
    rows = [row(n=1, start=10 + k) for k in range(5)] + [row(config="c3", n=1, start=10 + k) for k in range(5)]
    s = S.build(rows, None)
    assert set(s) == {"tag", "slo", "c1", "c3"}
    assert s["slo"] == {"ttft_p95_ms": 2000, "speed_p5_tps": 15.0, "error_rate_pct": 1.0}
    lv = s["c1"]["levels"][0]
    assert set(lv) >= {"n", "run", "requests", "error_rate_pct", "throughput_rps", "pass", "ttft_p95_ms",
                       "speed_p5_tps", "tokens_per_s"}

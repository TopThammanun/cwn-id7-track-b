import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

AI = Path(__file__).resolve().parents[1]
LOG_FORMAT = ("log_format hw '$request_id|$msec|$upstream_addr|$upstream_response_time|$request_time|$status|"
              "$request_method|$uri|hw-7b-rt7t0a';")


@pytest.mark.parametrize("name,ports", [("nginx_c1.conf", ["8001"]), ("nginx_c2.conf", ["8001"]),
                                        ("nginx.conf", ["8001", "8002"])])
def test_nginx_conf(name, ports):
    s = (AI / "serve" / name).read_text(encoding="utf-8")
    for must in [LOG_FORMAT,
                 'map $upstream_addr $hw_proxied { "" 0; default 1; }',
                 "access_log /root/hw/results/serving/nginx_access.log hw if=$hw_proxied;",
                 "access_log /root/hw/results/serving/nginx_local.log hw if=$hw_local;",
                 "error_log /root/hw/results/serving/nginx_error.log warn;",
                 "add_header X-Request-Id $request_id always;",
                 "add_header X-Upstream   $upstream_addr always;",
                 "client_max_body_size 32m;", "least_conn;", "proxy_buffering off;",
                 "proxy_next_upstream error timeout non_idempotent;", "listen 8080;",
                 "include /etc/nginx/hw_api_key.conf;", 'if ($http_authorization != "Bearer $hw_api_key")']:
        assert must in s, (name, must)
    up = re.search(r"upstream ai_backend \{(.*?)\}", s, re.S).group(1)
    assert up.strip().startswith("zone ai_backend 64k;")              # shared least_conn/max_fails state
    servers = re.findall(r"server (\S+) max_fails=1 fail_timeout=30s;", up)
    assert servers == [f"127.0.0.1:{p}" for p in ports]
    assert "sk-" not in s and "Bearer sk" not in s                   # no real key committed


def test_key_example_has_placeholder_only():
    s = (AI / "serve" / "hw_api_key.conf.example").read_text(encoding="utf-8")
    assert 'set $hw_api_key "<AI_API_KEY>";' in s


def _bash():
    for c in (os.environ.get("BASH_EXE"), "C:/Program Files/Git/bin/bash.exe", shutil.which("bash")):
        if c and Path(c).exists() and "system32" not in c.lower() and "windowsapps" not in c.lower():
            return c
    return None


@pytest.mark.skipif(_bash() is None, reason="no POSIX bash (Git Bash) available")
@pytest.mark.parametrize("script", ["serve/cluster.sh", "train/run_train.sh"])
def test_shell_syntax(script):
    r = subprocess.run([_bash(), "-n", str(AI / script).replace("\\", "/")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_cluster_flags():
    s = (AI / "serve" / "cluster.sh").read_text(encoding="utf-8")
    for must in ["--enable-lora", "--lora-modules \"$LORA_NAME=$ADAPTER_DIR\"", "--max-num-seqs \"$seqs\"",
                 "--gpu-memory-utilization \"$GPU_UTIL\"", "--host 127.0.0.1", "CUDA_VISIBLE_DEVICES=$g",
                 "--generation-config vllm"]:
        assert must in s, must
    assert "GPU_UTIL=${GPU_UTIL:-0.90}" in s and "LORA_NAME=triage" in s and "SEQS_BATCH=${SEQS_BATCH:-256}" in s

import hashlib
import random

from common import hw
import prepare_data as PD


def test_seed_and_identity():
    assert hw.SEED == int(hashlib.sha256(b"rt7t0axiapsj").hexdigest()[:8], 16) == 2785623519
    assert hw.TAG == "hw-7b-rt7t0a" and hw.NONCE[:6] == "rt7t0a"


def test_pools_sizes():
    tp, vp, fb = PD.pools(26872)
    assert (len(tp), len(vp), len(fb)) == (21498, 2687, 2687)
    assert all(i % 10 <= 7 for i in tp) and all(i % 10 == 8 for i in vp) and all(i % 10 == 9 for i in fb)


def test_split_reproducible_from_seed():
    train, val = PD.make_split(26872)
    assert len(train) == 8000 and len(val) == 800
    assert len(set(train)) == 8000 and len(set(val)) == 800
    assert train == sorted(train) and val == sorted(val)
    assert not set(train) & set(val)
    assert all(i % 10 != 9 for i in train + val)
    assert all(i % 10 <= 7 for i in train) and all(i % 10 == 8 for i in val)
    # literal formula of problem §2, each with its own Random(SEED)
    pool_t = [i for i in range(26872) if i % 10 in range(8)]
    pool_v = [i for i in range(26872) if i % 10 == 8]
    assert train == sorted(random.Random(2785623519).sample(pool_t, 8000))
    assert val == sorted(random.Random(2785623519).sample(pool_v, 800))
    assert PD.make_split(26872) == (train, val)
    assert PD.make_split(26872, seed=1)[0] != train


def test_order_and_time():
    ids = [f"id{i:03d}" for i in range(50)]
    o = hw.order(ids)
    assert o == sorted(ids, key=lambda i: hashlib.sha256(f"rt7t0axiapsj:{i}".encode()).hexdigest())
    assert sorted(o) == sorted(ids)
    s = hw.utc_ms(1798000000.1239)
    assert s == "2026-12-23T04:26:40.123Z"          # time.gmtime(1798000000) = 04:26:40
    assert hw.parse_utc_ms(s) == 1798000000123
    assert hw.sha256_text("  hello \n") == hashlib.sha256(b"hello").hexdigest()


def test_k6_guard():
    split = {"train:1": "I want a refund", "train:2": "Where is my order?", "val:3": "help me"}
    hidden = {"h1": "where is my order?", "h2": "  I want   a refund\n", "h3": "totally different"}
    exact, warn = PD.k6_check(split, hidden, {})
    assert exact == [("train:1", "h2")]
    assert warn == [("train:2", "h1")]
    exact, warn = PD.k6_check({"val:9": "x y"}, {"h9": "zzz"}, {"h9": hw.sha256_text("x y")})
    assert exact == [("val:9", "h9")]
    assert PD.k6_check({"a": "abc"}, {"h": "abd"}, {}) == ([], [])

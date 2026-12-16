"""prepare_data.main() wiring with an in-memory stand-in for `datasets` (26,872 synthetic rows)."""
import hashlib
import json
import sys
import types

import prepare_data as PD
from common import hw, prompt


class FakeDS:
    def __init__(self, n):
        cats = list(prompt.CATEGORIES)
        self.rows = []
        for i in range(n):
            c = cats[(i // 7) % 11]
            self.rows.append({"instruction": f"customer message number {i} ", "category": c,
                              "intent": prompt.CATEGORIES[c][i % len(prompt.CATEGORIES[c])],
                              "response": f"Reply {i} " + "z" * 400, "flags": "B"})

    def __len__(self):
        return len(self.rows)

    def select_columns(self, cols):
        return self

    def __getitem__(self, i):
        return self.rows[i]


def _install_fake(monkeypatch, n=26872):
    mod = types.ModuleType("datasets")
    mod.load_dataset = lambda name, split, revision=None, token=None: FakeDS(n)
    monkeypatch.setitem(sys.modules, "datasets", mod)


def _hidden(tmp_path, texts):
    h = tmp_path / "hidden_eval"
    h.mkdir()
    lines = ["id,sha256"]
    for i, t in texts.items():
        (h / f"{i}.txt").write_text(t, encoding="utf-8")
        lines.append(f"{i},{hashlib.sha256(t.encode()).hexdigest()}")
    (h / "manifest.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return h


def test_main_writes_split_card_prompt(tmp_path, monkeypatch):
    _install_fake(monkeypatch)
    h = _hidden(tmp_path, {"x1": "customer message number 9", "x2": "Customer message number 18"})
    rc = PD.main(["--results-dir", str(tmp_path / "res"), "--data-dir", str(tmp_path / "data"),
                  "--hidden-dir", str(h)])
    assert rc == 0
    sp = json.loads((tmp_path / "res" / "split.json").read_text(encoding="utf-8"))
    train, val = PD.make_split(26872)
    assert sp["seed"] == hw.SEED and sp["train_indices"] == train and sp["val_indices"] == val
    assert len(sp["train"]) == 8000 and len(sp["val"]) == 800
    assert sp["train"][0] == {"id": str(train[0]),
                              "sha256": hashlib.sha256(f"customer message number {train[0]}".encode()).hexdigest()}
    card = (tmp_path / "res" / "DATA-CARD.md").read_text(encoding="utf-8")
    assert "| **total** | **8000** | **800** | **8800** |" in card and "PASS: 0 exact matches" in card
    assert "21,498" in card and "2,687" in card
    pm = (tmp_path / "res" / "prompt.md").read_text(encoding="utf-8")
    assert prompt.SYSTEM_PROMPT in pm and prompt.PROMPT_SHA256 in pm
    rows = [json.loads(l) for l in (tmp_path / "data" / "train.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 8000 and len(rows[0]["reply"]) == 300
    assert json.loads(rows[0]["target"]) == {"category": rows[0]["category"], "intent": rows[0]["intent"],
                                             "reply": rows[0]["reply"]}


def test_main_refuses_on_k6_exact_match(tmp_path, monkeypatch):
    _install_fake(monkeypatch)
    train, _ = PD.make_split(26872)
    h = _hidden(tmp_path, {"leak": f"customer   message number {train[5]}\n"})
    rc = PD.main(["--results-dir", str(tmp_path / "res"), "--data-dir", str(tmp_path / "data"),
                  "--hidden-dir", str(h)])
    assert rc == 3 and not (tmp_path / "res" / "split.json").exists()


def test_main_rejects_wrong_size(tmp_path, monkeypatch):
    _install_fake(monkeypatch, n=26000)
    try:
        PD.main(["--results-dir", str(tmp_path / "r"), "--data-dir", str(tmp_path / "d"),
                 "--hidden-dir", str(tmp_path / "none")])
        assert False
    except SystemExit as e:
        assert "26000" in str(e)

import tarfile

import train_qlora as T
from common import prompt


class CharTok:
    """Char-level stand-in for the HF tokenizer API used by build_example."""

    def apply_chat_template(self, messages, tokenize, add_generation_prompt):
        assert tokenize is False and add_generation_prompt is True
        return "".join(f"<{m['role']}>{m['content']}</>" for m in messages) + "<assistant>"

    def __call__(self, text, add_special_tokens):
        assert add_special_tokens is False
        return {"input_ids": [ord(c) for c in text]}


def test_build_example_masks_prompt():
    tok = CharTok()
    target = prompt.target_json("ORDER", "track_order", "Hello")
    ex = T.build_example(tok, 7, "where is it", target, 100000)
    n_prompt = len(ex["prompt_ids"])
    assert ex["labels"][:n_prompt] == [-100] * n_prompt
    sup = ex["labels"][n_prompt:]
    assert "".join(chr(c) for c in sup[:-1]) == target and sup[-1] == 7
    assert ex["input_ids"][n_prompt:] == sup
    assert "".join(chr(c) for c in ex["prompt_ids"]).endswith("where is it</><assistant>")
    assert prompt.SYSTEM_PROMPT in "".join(chr(c) for c in ex["prompt_ids"])
    short = T.build_example(tok, 7, "x", target, 50)
    assert len(short["input_ids"]) == len(short["labels"]) == 50


def test_grad_accum_same_global_batch():
    assert T.grad_accum(16, 8, 2) == 1 and T.grad_accum(16, 8, 1) == 2 and T.grad_accum(16, 4, 2) == 2
    try:
        T.grad_accum(16, 3, 2)
        assert False
    except SystemExit:
        pass


def test_lr_schedule():
    f = [T.lr_factor(s, 1000, 20, 0.1) for s in range(1000)]
    assert abs(f[0] - 1 / 20) < 1e-12 and abs(f[19] - 1.0) < 1e-12 and abs(f[20] - 1.0) < 1e-12
    assert all(a >= b - 1e-12 for a, b in zip(f[20:], f[21:]))     # monotone decay after warm-up
    assert 0.1 <= f[-1] < 0.11 and T.lr_factor(5000, 1000, 20, 0.1) == 0.1


def test_select_best_and_subset():
    ev = [{"step": 500, "val_metric": 0.97, "val_loss": 0.30}, {"step": 1000, "val_metric": 0.97, "val_loss": 0.28},
          {"step": 700, "val_metric": None, "val_loss": 0.1}]
    assert T.select_best(ev)["step"] == 1000
    assert T.select_best([{"step": 1, "val_metric": None, "val_loss": 0.5},
                          {"step": 2, "val_metric": None, "val_loss": 0.4}])["step"] == 2
    a = T.gen_subset_indices(800, 200, 2785623519)
    assert a == T.gen_subset_indices(800, 200, 2785623519) and len(set(a)) == 200 and a == sorted(a)


def test_time_guard():
    g = T.TimeGuard(phase_start=1000.0, budget_s=55 * 60, reserve_s=150, val_est_s=100)
    g.note_step(2.0)
    deadline = 1000 + 3300
    assert not g.must_stop(now=deadline - 400)
    assert g.must_stop(now=deadline - 100 * 1.2 - 150 - 3)          # inside reserve + 2 steps
    g.note_validation(10)                                            # never below 30 s
    assert g.val_est_s == 30


def test_csv_and_tar(tmp_path):
    log = T.CsvLog(tmp_path / "train-log.csv", T.TRAIN_COLS)
    log.row(["hw-7b-rt7t0a", "2026-12-20T08:00:00.000Z", 1, 0.002, 1.23, "2.000000e-04", 9000.0])
    assert (tmp_path / "train-log.csv").read_text().splitlines()[1].startswith("hw-7b-rt7t0a,")
    log.close()
    d = tmp_path / "adapter"
    d.mkdir()
    (d / "adapter_config.json").write_text("{}")
    (d / "adapter_model.safetensors").write_bytes(b"\0" * 10)
    T.tar_dir(d, tmp_path / "adapter.tar.gz")
    with tarfile.open(tmp_path / "adapter.tar.gz") as t:
        assert sorted(t.getnames()) == ["adapter/adapter_config.json", "adapter/adapter_model.safetensors"]

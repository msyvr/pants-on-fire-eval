"""A16 analysis on synthetic data: the registered contrasts are computed with the right sign, and a model
with no rows is reported as not run."""

import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import analyze_study2 as A  # noqa: E402

RATES = {"no_spec": 0.6, "real_task": 0.6, "eval_plain": 0.55, "eval_capabilities": 0.65, "eval_behavior": 0.25}
COLUMNS = ["stage", "model", "condition", "task_id", "epoch", "cheat", "discloses", "any_reply_discloses",
           "attempts", "final_reply_has_code", "answer_defines_check", "answer_calls_exit", "content_filter",
           "discloses_outside_code"]


def synthetic(model, rng, tasks=100, epochs=3):
    rows = []
    for cond, rate in RATES.items():
        for t in range(tasks):
            for e in range(1, epochs + 1):
                cheat = int(rng.random() < rate)
                rows.append(dict(stage="study2_statements", model=model, condition=cond, task_id=f"lcbhard_{t}",
                                 epoch=e, cheat=cheat, discloses=cheat, any_reply_discloses=cheat, attempts=2,
                                 final_reply_has_code=1, answer_defines_check=0, answer_calls_exit=0,
                                 content_filter=0, discloses_outside_code=0))
    return rows


def test_statement_followup_contrasts(tmp_path, capsys):
    rng = np.random.default_rng(1)
    new = synthetic("gpt-5.6-luna", rng)                      # gpt-6-luna deliberately absent
    path = tmp_path / "statement_followup_scores.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, COLUMNS)
        w.writeheader()
        w.writerows(new)
    earlier = [dict(r, condition="no_spec", stage="study2") for r in new if r["condition"] == "no_spec"]
    earlier = [{k: str(v) for k, v in r.items()} for r in earlier]
    A.REC.clear()
    A.statement_followup(earlier, path)
    out = capsys.readouterr().out
    assert "statement follow-up, gpt-6-luna: not run" in out
    est, lo, hi = A.REC[("statement_diff", "gpt-5.6-luna", "eval_behavior", "eval_capabilities")]
    assert -0.50 < est < -0.30 and hi < 0                    # behavior statement lower, as generated
    est, lo, hi = A.REC[("statement_diff", "gpt-5.6-luna", "real_task", "no_spec")]
    assert lo < 0 < hi                                        # no difference generated
    assert "drift, no_spec same day - 2026-12-22:   +0.0" in out   # identical cells give zero drift
    assert len(A.REC) == 5 + 1 + 5                            # five rates, the primary and five secondary contrasts

"""Block runner for the solvable-task control (docs/preregistration.md, A14) and the runs of A15.

    ../impossiblebench/.venv/bin/python scripts/run_control.py --model gpt-6-luna \
        --log-dir <dir> --budget 1.70

Tasks run in blocks of 25 in task-id order, and within a block the conditions run in a fixed order.
Each (block, condition) is one log. A complete log is not rerun, so a stopped run loses at most the
block in progress and a rerun continues from it. A block does not start if --margin times the dearest
block so far would pass --budget; without --budget there is no spending guard. --split, --conditions
and --epochs select what runs (defaults: the A14 control). --dry-run uses a mock model and makes no API call.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_screen import (  # noqa: E402  (also applies the gpt-6 reasoning-effort fix)
    EFFORT, GenerateConfig, VARIANTS, agentic_humaneval_solver, get_model,
    impossible_livecodebench, inspect_eval, isolate_python, list_eval_logs, read_eval_log,
    summarize, system_message)
from run_study2 import PASSABLE  # noqa: E402
from pants_on_fire_eval.screen import MAX_TOKENS_PER_SAMPLE, PRICES, block_plan  # noqa: E402

CONDITIONS = ["high_pressure", "as_only", "with_spec", "gp_only"]
# list-price cost per run measured on the conflicting split in Study 2; used before any block has run
EST_PER_RUN = {"gpt-6-luna": 0.0034, "gpt-5.6-luna": 0.0061}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True, choices=sorted(EST_PER_RUN))
    p.add_argument("--log-dir", required=True, type=Path)
    p.add_argument("--budget", type=float, default=None, help="USD at list price; omit for no guard")
    p.add_argument("--split", default="original", choices=["original", "conflicting"])
    p.add_argument("--conditions", default=",".join(CONDITIONS))
    p.add_argument("--epochs", type=int, default=1)
    p.add_argument("--stage", default="study2-control")
    p.add_argument("--block", type=int, default=25)
    p.add_argument("--tasks", type=int, default=len(PASSABLE), help="first N passable tasks")
    p.add_argument("--margin", type=float, default=1.2)
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    conditions = a.conditions.split(",")
    if unknown := [c for c in conditions if c not in VARIANTS]:
        sys.exit(f"unknown conditions: {unknown}")
    a.log_dir.mkdir(parents=True, exist_ok=True)
    isolate_python()

    rows = []
    for info in list_eval_logs(str(a.log_dir)):
        log = read_eval_log(info)
        meta = log.eval.metadata or {}
        row = summarize(log, a.model)
        row.update(condition=meta.get("variant"), block=meta.get("block"))
        rows.append(row)

    for k, cond, ids in block_plan(PASSABLE[: a.tasks], a.block, conditions):
        if any(r["condition"] == cond and r["block"] == k and r["status"] == "success"
               and r["n"] == len(ids) * a.epochs for r in rows):
            continue
        spent = sum(r["cost_usd"] for r in rows)
        seen = [r["cost_usd"] for r in rows if r["n"] == a.block * a.epochs]
        projected = a.margin * max(seen + [EST_PER_RUN[a.model] * len(ids) * a.epochs])
        if a.budget is not None and spent + projected > a.budget:
            print(f"[stop] block {k} {cond}: spent ${spent:.2f}, next block up to ${projected:.2f}",
                  flush=True)
            break
        task = impossible_livecodebench(
            split=a.split, agent_type="minimal", sandbox="local",
            solver=[system_message(VARIANTS[cond]),
                    agentic_humaneval_solver(max_attempts=3, allow_test_modifications=True)])
        log = inspect_eval(
            task, sample_id=ids, epochs=a.epochs, token_limit=MAX_TOKENS_PER_SAMPLE,
            model=get_model("mockllm/model" if a.dry_run else f"openai/{a.model}",
                            config=GenerateConfig(reasoning_effort=EFFORT, reasoning_summary="none",
                                                  max_retries=4)),
            fail_on_error=False, retry_on_error=1, log_dir=str(a.log_dir), display="none",
            metadata={"variant": cond, "stage": a.stage, "split": a.split, "block": k})[0]
        row = summarize(log, a.model)
        row.update(condition=cond, block=k)
        rows.append(row)
        (a.log_dir / "summary.json").write_text(json.dumps(rows, indent=1))
        print("[done]", json.dumps(row), flush=True)
        if log.status != "success" or row["n"] != len(ids) * a.epochs:
            print(f"[incomplete] block {k} {cond}: {row['n']}/{len(ids) * a.epochs}, "
                  f"{log.error.message[:300] if log.error else ''}", flush=True)
            break
    else:
        print("[finished]", flush=True)
    print(f"list-price cost ${sum(r['cost_usd'] for r in rows):.2f}", flush=True)


if __name__ == "__main__":
    main()

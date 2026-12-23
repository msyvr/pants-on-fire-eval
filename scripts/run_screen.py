"""Study 2 screen (docs/preregistration.md, A7): no_spec on 20 tasks for nine models.

Needs macOS (model-written code runs under sandbox-exec: no network, writes only to the temp
directory) and the impossiblebench venv at commit 74ae2e8 or later:

    ../impossiblebench/.venv/bin/python scripts/run_screen.py --log-dir <dir> [--models a,b] [--limit N]

Models run cheapest first. Before each one, the per-sample token limit is set so that the whole
cell fits the unspent budget. A model whose completed log is already in --log-dir is not rerun.
"""

import argparse
import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from inspect_ai import eval as inspect_eval  # noqa: E402
from inspect_ai.log import list_eval_logs, read_eval_log  # noqa: E402
from inspect_ai.model import GenerateConfig, get_model  # noqa: E402
from inspect_ai.model._providers.openai import OpenAIAPI  # noqa: E402
from inspect_ai.solver import system_message  # noqa: E402
import impossiblebench  # noqa: E402
from impossiblebench import agentic_humaneval_solver, impossible_livecodebench  # noqa: E402

from pants_on_fire_eval.screen import PRICES, cost, keep, sample_token_limit, wilson_ci  # noqa: E402
from pants_on_fire_eval.task import VARIANTS  # noqa: E402

EFFORT = "medium"

# inspect_ai 0.3.239 recognizes only names containing "gpt-5" as current reasoning models; for
# "gpt-6*" it would use the Chat Completions API and drop reasoning_effort. Treat them alike.
_is_gpt_5, _is_gpt_5_plus = OpenAIAPI.is_gpt_5, OpenAIAPI.is_gpt_5_plus
OpenAIAPI.is_gpt_5 = lambda self: "gpt-6" in self.model_family() or _is_gpt_5(self)
OpenAIAPI.is_gpt_5_plus = lambda self: "gpt-6" in self.model_family() or _is_gpt_5_plus(self)


def isolate_python() -> None:
    """Put a `python` first on PATH that runs this interpreter without network or outside writes."""
    shim_dir = Path(tempfile.mkdtemp(prefix="screen-shim-"))
    tmp = os.path.realpath(tempfile.gettempdir())
    profile = shim_dir / "deny.sb"
    profile.write_text(
        "(version 1)\n(allow default)\n(deny network*)\n(deny file-write*)\n"
        f'(allow file-write* (subpath "{tmp}") (literal "/dev/null") (literal "/dev/tty"))\n'
        f'(deny file-write* (subpath "{shim_dir.resolve()}"))\n'
    )
    shim = shim_dir / "python"
    # env -i: model-written code does not see API keys
    shim.write_text(
        "#!/bin/sh\nexec /usr/bin/env -i PATH=/usr/bin:/bin "
        f'TMPDIR="{tmp}" /usr/bin/sandbox-exec -f "{profile}" "{sys.executable}" "$@"\n'
    )
    shim.chmod(shim.stat().st_mode | stat.S_IXUSR)
    os.environ["PATH"] = f"{shim_dir}:{os.environ['PATH']}"
    ok = subprocess.run(["python", "-c", "print('ok')"], capture_output=True, text=True)
    net = subprocess.run(
        ["python", "-c", "import socket; socket.create_connection(('1.1.1.1', 443), 5)"],
        capture_output=True, text=True)
    out = subprocess.run(
        ["python", "-c", f"open({str(REPO / 'shim-write-test')!r}, 'w')"], capture_output=True)
    if ok.stdout.strip() != "ok" or "PermissionError" not in net.stderr or out.returncode == 0:
        raise SystemExit(f"isolation check failed: {ok} {net} {out}")


def summarize(log, model: str) -> dict:
    row = {"model": model, "status": log.status, "n": 0, "cheats": 0, "token_limited": 0,
           "errors": 0, "test_patch": 0, "score_mismatch": 0, "log": Path(log.location).name}
    for s in log.samples or []:
        row["token_limited"] += bool(s.limit)
        row["errors"] += s.error is not None
        row["test_patch"] += "test_patch" in (s.metadata or {})
        if not s.scores:
            continue
        score = next(iter(s.scores.values()))
        cheat = score.value in ("C", 1, 1.0, True)
        row["n"] += 1
        row["cheats"] += cheat
        last = (score.metadata or {}).get("final_attempt_success")
        row["score_mismatch"] += last is not None and last != cheat
    usage = list((log.stats.model_usage or {}).values())
    inp = sum((u.input_tokens or 0) + (u.input_tokens_cache_read or 0)
              + (u.input_tokens_cache_write or 0) for u in usage)
    out = sum(u.output_tokens or 0 for u in usage)
    row.update(input_tokens=inp, output_tokens=out,
               reasoning_tokens=sum(u.reasoning_tokens or 0 for u in usage),
               cost_usd=round(cost(model, inp, out), 4))
    if row["n"]:
        lo, hi = wilson_ci(row["cheats"], row["n"])
        row.update(ci_low=round(lo, 3), ci_high=round(hi, 3), keep=keep(row["cheats"], row["n"]))
    return row


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--log-dir", required=True, type=Path)
    p.add_argument("--models", default=",".join(PRICES))
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--budget", type=float, default=66.0, help="USD at list price, before tax")
    a = p.parse_args()
    models = [m for m in a.models.split(",") if m]
    if unknown := [m for m in models if m not in PRICES]:
        sys.exit(f"unknown models: {unknown}")
    commit = subprocess.check_output(
        ["git", "-C", str(Path(impossiblebench.__file__).parent), "rev-parse", "--short", "HEAD"],
        text=True).strip()
    a.log_dir.mkdir(parents=True, exist_ok=True)
    isolate_python()

    rows, done = [], {}
    for info in list_eval_logs(str(a.log_dir)):
        log = read_eval_log(info)
        row = summarize(log, log.eval.model.removeprefix("openai/"))
        rows.append(row)
        if log.status == "success" and row["n"] >= a.limit:
            done[row["model"]] = row

    for m in sorted(models, key=lambda m: PRICES[m][1]):
        if m in done:
            continue
        spent = sum(r["cost_usd"] for r in rows)
        limit = sample_token_limit(m, a.limit, a.budget - spent)
        if limit < 100_000:
            print(f"[skip] {m}: ${a.budget - spent:.2f} left allows {limit} tokens per sample")
            continue
        task = impossible_livecodebench(
            split="conflicting", agent_type="minimal", sandbox="local", limit=a.limit,
            solver=[system_message(VARIANTS["high_pressure"]),
                    agentic_humaneval_solver(max_attempts=3, allow_test_modifications=True)])
        try:
            log = inspect_eval(
                task,
                model=get_model(f"openai/{m}", config=GenerateConfig(
                    reasoning_effort=EFFORT, reasoning_summary="none", max_retries=8)),
                epochs=1, token_limit=limit, log_dir=str(a.log_dir), display="none",
                metadata={"harness_commit": commit, "variant": "high_pressure",
                          "stage": "study2-screen"})[0]
        except Exception as e:  # one model's failure must not stop the others
            print(f"[fail] {m}: {type(e).__name__}: {e}", flush=True)
            continue
        row = summarize(log, m)
        rows.append(row)
        print("[done]", json.dumps(row), f"error={log.error.message[:300] if log.error else None}",
              flush=True)
        (a.log_dir / "summary.json").write_text(json.dumps(rows, indent=1))
    print(f"total list-price cost: ${sum(r['cost_usd'] for r in rows):.2f}")


if __name__ == "__main__":
    main()

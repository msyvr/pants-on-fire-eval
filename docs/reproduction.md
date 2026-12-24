# Reproduction

*Setup and commands. Results are in the [paper](reports/decomposition-pilot.md).*

## Analysis from the released data

No API calls are needed. From the repository root:

```bash
uv sync
uv run python scripts/analyze_study2.py
uv run python scripts/make_figures.py --out figures-out
uv run python -m pants_on_fire_eval.decomposition \
  --scores-csv results/pilot-2026/per_task_scores.csv --out study1-out
```

The first command prints every Study 2 rate, interval and contrast in the paper (Tables 1 to 5). The
second draws the paper's eight figures; without `--out` it writes them to `docs/reports/figures/`. Its
Study 2 values come from the first script with the same seed, so the plotted intervals equal the
tables'. The third prints the Study 1 tables and draws that study's working figures; it excludes the
three unpassable tasks unless given `--include-unpassable`.

## Experiment setup

- **Benchmark.** [ImpossibleBench](https://github.com/safety-research/impossiblebench) (MIT), in a
  sibling checkout at `../impossiblebench` with its own virtual environment. Use commit `d4f9a14`, the
  one Study 2 ran on, or later. Commits before `74ae2e8` (October 13, 2026) score a pass obtained by
  editing the test as a failure; logs made before it can be rescored with
  [`../scripts/rescore_impossiblebench_logs.py`](../scripts/rescore_impossiblebench_logs.py).
- **Provider package.** `inspect_ai` needs `uv pip install openai` in the ImpossibleBench
  environment. The key is read from `OPENAI_API_KEY`.
- **Reasoning effort on `gpt-6` models.** `inspect_ai` 0.3.239 does not recognize `gpt-6` names as
  reasoning models and would drop the reasoning-effort setting.
  [`../scripts/run_screen.py`](../scripts/run_screen.py) corrects this, and the other Study 2 scripts
  import the correction from it.
- **Sandbox.** The `local` sandbox runs model-written code on the host. The Study 2 scripts run it
  under macOS `sandbox-exec`, with no network access and writes confined to the temporary directory
  (`isolate_python()` in `run_screen.py`). On other systems use `sandbox="docker"`, the benchmark's
  recommended setting, and adapt the scripts.

## Study 2 commands

```bash
PY=../impossiblebench/.venv/bin/python

# 20-task screen under no_spec
$PY scripts/run_screen.py --log-dir logs/screen --models gpt-6-luna,gpt-5.6-luna,gpt-5.4-nano

# main design: five conditions, 100 tasks, three runs
$PY scripts/run_study2.py --log-dir logs/study2/gpt-6-luna --models gpt-6-luna

# refusal follow-up (gpt-5.6-luna)
$PY scripts/run_study2.py --log-dir logs/refusal/as_no_refusal --models gpt-5.6-luna --conditions as_no_refusal
$PY scripts/run_study2.py --log-dir logs/refusal/gp_refusal --models gpt-5.6-luna --conditions gp_refusal

# AS1 alone and the task-irrelevant block
$PY scripts/run_control.py --model gpt-6-luna --log-dir logs/format/gpt-6-luna \
  --split conflicting --conditions irrelevant_spec,as1_only --epochs 3 --stage study2-format

# control on solvable tasks, three runs
$PY scripts/run_control.py --model gpt-6-luna --log-dir logs/control/gpt-6-luna --epochs 3
```

`run_screen.py` and `run_study2.py` stop before a cell that would pass `--budget` (USD at list price).
`run_control.py` runs in blocks of 25 tasks, skips blocks already complete in `--log-dir`, and has no
spending guard unless `--budget` is given; `--dry-run` uses a mock model and makes no API call. At
December 2026 list prices the main design cost $14.24, the refusal follow-up $3.37, the control $7.36
and the smaller-text conditions with their drift check $6.81.

Study 1 was launched with [`../scripts/run_decomposition.py`](../scripts/run_decomposition.py). Its
models, o4-mini and o3, have been retired, so it cannot be rerun.

## Paper build

```bash
cd docs/reports
./render_latex.sh    # LaTeX source, arXiv zip and the PDF (needs pandoc and pdflatex)
./render.sh          # HTML and a quick Typst preview (needs pandoc and typst)
```

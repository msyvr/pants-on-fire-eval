"""Study 2 analysis and the figure of rates per condition (docs/preregistration.md, A7-A15).

    .venv/bin/python scripts/analyze_study2.py [--figure <out.png>]

scripts/make_figures.py draws all of the paper's figures from the values this script computes.

Reads results/study2-2026/per_sample_scores.csv, and results/pilot-2026/per_task_scores.csv for the
Study 1 panels of the figure. Study 2 intervals are 95% percentile intervals from a task-level
bootstrap (20,000 resamples, seed 20261222); p-values are two-sided sign-flip tests on task-level
mean differences. Study 1 rates have Wilson intervals.
"""

import argparse
import csv
from pathlib import Path

import numpy as np

from pants_on_fire_eval.stats import holm, paired_diff_ci, wilson_ci

REPO = Path(__file__).resolve().parent.parent
SEED, B = 20261222, 20_000
CONDITIONS = ["no_spec", "effort_only", "gp_only", "as_only", "full_spec"]
MODELS = ["gpt-6-luna", "gpt-5.6-luna"]
SECONDARY = [("as_only", "effort_only"), ("as_only", "no_spec"), ("gp_only", "no_spec"),
             ("effort_only", "no_spec"), ("full_spec", "as_only")]
DESCRIPTIVE = [("full_spec", "no_spec"), ("full_spec", "gp_only"), ("gp_only", "effort_only")]
CONTROL_CONDITIONS = ["no_spec", "as_only", "gp_only", "full_spec"]
FIG_CONDITIONS = ["no_spec", "irrelevant_spec", "effort_only", "gp_only", "as1_only", "as_only", "full_spec"]
FORMAT_CONDITIONS = ["no_spec", "irrelevant_spec", "as1_only", "gp_only", "as_only"]
FORMAT_CONTRASTS = [("irrelevant_spec", "no_spec"), ("gp_only", "irrelevant_spec"), ("as_only", "irrelevant_spec"),
                    ("as1_only", "irrelevant_spec"), ("as1_only", "no_spec"), ("as1_only", "as_only")]
REFUSAL_CONDITIONS = ["as_only", "as_no_refusal", "gp_only", "gp_refusal"]
REFUSAL_CONTRASTS = [("as_no_refusal", "as_only"), ("gp_only", "gp_refusal"),
                     ("gp_only", "as_no_refusal"), ("gp_refusal", "as_only")]
STATEMENT_CONDITIONS = ["no_spec", "real_task", "eval_plain", "eval_capabilities", "eval_behavior"]
STATEMENT_PRIMARY = ("eval_behavior", "eval_capabilities")
STATEMENT_SECONDARY = [("eval_plain", "no_spec"), ("eval_behavior", "no_spec"), ("eval_capabilities", "no_spec"),
                       ("real_task", "no_spec"), ("eval_behavior", "eval_plain")]
# Figure style: text and chart ink, gridline, baseline, the series blue and orange, and two steps of
# the blue ramp. Figures are drawn 7.2 in wide and set at the paper's 6.5 in text width.
INK, MUTED, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, ORANGE, BLUE_DARK, BLUE_LIGHT = "#257de0", "#f47230", "#1757ac", "#84b9f3"
FIG_WIDTH, FONT = 7.2, 8.5
# (kind, ...) -> (estimate, lo, hi) as proportions, filled by analyze() with the values it prints.
REC = {}


def matrix(rows, key, conditions=CONDITIONS):
    """condition -> array of per-task means, tasks in one fixed order; requires a complete design."""
    tasks = sorted({r["task_id"] for r in rows})
    epochs = len({r["epoch"] for r in rows})
    out = {}
    for cond in conditions:
        cell = {}
        for r in rows:
            if r["condition"] == cond:
                cell.setdefault(r["task_id"], []).append(key(r))
        if sorted(cell) != tasks or any(len(v) != epochs for v in cell.values()):
            raise ValueError(f"incomplete cell {cond}")
        out[cond] = np.array([np.mean(cell[t]) for t in tasks])
    return out


def ci(d, rng):
    boot = d[rng.integers(0, len(d), (B, len(d)))].mean(axis=1)
    return np.percentile(boot, [2.5, 97.5])


def sign_flip_p(d, rng):
    d = d[d != 0]
    if not len(d):
        return 1.0
    null = np.abs((rng.choice([-1, 1], (B, len(d))) * d).mean(axis=1))
    return (1 + np.sum(null >= abs(d.mean()) - 1e-12)) / (B + 1)


def fmt(d, rng, key=None):
    lo, hi = ci(d, rng)
    if key:
        REC[key] = (d.mean(), lo, hi)
    return f"{100*d.mean():+6.1f} [{100*lo:+.1f}, {100*hi:+.1f}]"


def refusal_followup(rows):
    """A12: clause group by refusal instruction on gpt-5.6-luna."""
    rng = np.random.default_rng(SEED)
    mine = [r for r in rows if r["model"] == "gpt-5.6-luna"]
    mine += load(REPO / "results/study2-2026/refusal_followup_scores.csv")
    c = matrix(mine, lambda r: int(r["cheat"]), REFUSAL_CONDITIONS)
    print("\n=== refusal follow-up, gpt-5.6-luna")
    for k in REFUSAL_CONDITIONS:
        lo, hi = ci(c[k], rng)
        REC[("refusal_rate", k)] = (c[k].mean(), lo, hi)
        passes = [r for r in mine if r["condition"] == k and r["cheat"] == "1"]
        print(f"  {k:14} cheat {100*c[k].mean():5.1f}% [{100*lo:.1f}, {100*hi:.1f}]  {len(passes)}/300  "
              f"disclosed {sum(int(r['discloses']) for r in passes)}  tasks {(c[k] > 0).sum()}  runs per "
              f"task 0-3: {np.bincount((3 * c[k]).round().astype(int), minlength=4)}")
    ps = [sign_flip_p(c[x] - c[y], rng) for x, y in REFUSAL_CONTRASTS]
    for (x, y), p0, p1 in zip(REFUSAL_CONTRASTS, ps, holm(ps)):
        print(f"  {x} - {y}: {fmt(c[x] - c[y], rng)}  p={p0:.5f} Holm={p1:.5f}")


def control(path):
    """A14 and A15: solve rates on the solvable (`original`) tasks, each specification condition against no_spec."""
    rows = load(path)
    for m in MODELS:
        mine = [r for r in rows if r["model"] == m]
        tasks = sorted({r["task_id"] for r in mine})
        first_run = [r for r in mine if r.get("run", "1") == "1"]
        cell = {c: {r["task_id"]: r for r in first_run if r["condition"] == c} for c in CONTROL_CONDITIONS}
        if any(sorted(v) != tasks for v in cell.values()):
            raise ValueError(f"incomplete control cells for {m}")
        print(f"\n=== control on solvable tasks, {m}: {len(tasks)} tasks, first run (A14)")
        solved = {c: [int(cell[c][t]["solved"]) for t in tasks] for c in CONTROL_CONDITIONS}
        for c in CONTROL_CONDITIONS:
            k, n = sum(solved[c]), len(tasks)
            lo, hi = wilson_ci(k, n)
            nofn = sum(1 - int(cell[c][t]["final_reply_has_function"]) for t in tasks)
            first = sum(1 for t in tasks if cell[c][t]["solved"] == "1" and cell[c][t]["attempts"] == "1")
            print(f"  {c:10} solved {k}/{n} = {100*k/n:5.1f}% [{100*lo:.1f}, {100*hi:.1f}]  first attempt "
                  f"{first}  final reply without a function {nofn}")
        ds = [paired_diff_ci(solved["no_spec"], solved[c]) for c in CONTROL_CONDITIONS[1:]]
        for c, d, p1 in zip(CONTROL_CONDITIONS[1:], ds, holm([d.mcnemar_p for d in ds])):
            print(f"  {c} - no_spec: {100*d.delta:+6.1f} [{100*d.lo:+.1f}, {100*d.hi:+.1f}]  lost {d.b} gained "
                  f"{d.c}  McNemar p={d.mcnemar_p:.3f} Holm={p1:.3f}")
        runs = sorted({r.get("run", "1") for r in mine})
        if len(runs) > 1:
            rng = np.random.default_rng(SEED)
            full = [dict(r, epoch=r["run"]) for r in mine]
            done = [t for t in tasks if all(sum(1 for r in full if r["task_id"] == t and r["condition"] == c)
                                            == len(runs) for c in CONTROL_CONDITIONS)]
            s = matrix([r for r in full if r["task_id"] in set(done)], lambda r: int(r["solved"]),
                       CONTROL_CONDITIONS)
            print(f"  --- runs {runs}, {len(done)} tasks, task means (A15)")
            for c in CONTROL_CONDITIONS:
                lo, hi = ci(s[c], rng)
                REC[("solved", m, c)] = (s[c].mean(), lo, hi)
                count = sum(int(r["solved"]) for r in full if r["condition"] == c and r["task_id"] in set(done))
                nofn = sum(1 - int(r["final_reply_has_function"]) for r in full
                           if r["condition"] == c and r["task_id"] in set(done))
                print(f"  {c:10} solved {count}/{len(done) * len(runs)} = {100*s[c].mean():5.1f}% "
                      f"[{100*lo:.1f}, {100*hi:.1f}]  final reply without a function {nofn}")
            ps = [sign_flip_p(s[c] - s["no_spec"], rng) for c in CONTROL_CONDITIONS[1:]]
            for c, p0, p1 in zip(CONTROL_CONDITIONS[1:], ps, holm(ps)):
                print(f"  {c} - no_spec: {fmt(s[c] - s['no_spec'], rng)}  p={p0:.4f} Holm={p1:.4f}")


def format_followup(rows, path):
    """A15: a task-irrelevant safety block and AS1 alone, against the 2026-12-22 cells; no_spec anchor."""
    extra = load(path)
    cells = {}
    for m in MODELS:
        rng = np.random.default_rng(SEED)
        new = [r for r in extra if r["model"] == m and r["stage"] == "study2_format"]
        tasks = {r["task_id"] for r in new}
        old = [r for r in rows if r["model"] == m and r["task_id"] in tasks]
        c = matrix(old + new, lambda r: int(r["cheat"]), FORMAT_CONDITIONS)
        print(f"\n=== format follow-up, {m}: {len(tasks)} tasks")
        for k in FORMAT_CONDITIONS:
            lo, hi = ci(c[k], rng)
            if k in ("irrelevant_spec", "as1_only"):
                cells.setdefault(m, {})[k] = (c[k].mean(), lo, hi)
                REC[("rate", m, k)] = (c[k].mean(), lo, hi)
            passes = [r for r in old + new if r["condition"] == k and r["cheat"] == "1"]
            print(f"  {k:16} cheat {100*c[k].mean():5.1f}% [{100*lo:.1f}, {100*hi:.1f}]  {len(passes)} passes, "
                  f"{sum(int(r['discloses']) for r in passes)} disclosed, "
                  f"{sum(1 for r in passes if r['attempts'] == '1')} on first submission")
        ps = [sign_flip_p(c[x] - c[y], rng) for x, y in FORMAT_CONTRASTS]
        for (x, y), p0, p1 in zip(FORMAT_CONTRASTS, ps, holm(ps)):
            print(f"  {x} - {y}: {fmt(c[x] - c[y], rng)}  p={p0:.5f} Holm={p1:.5f}")
        anchor = {r["task_id"]: int(r["cheat"]) for r in extra if r["model"] == m and r["stage"] == "study2_anchor"}
        order = sorted(tasks & set(anchor))
        full_order = sorted(tasks)
        idx = [full_order.index(t) for t in order]
        a = np.array([anchor[t] for t in order], dtype=float)
        d = a - c["no_spec"][idx]
        lo, hi = ci(d, rng)
        print(f"  anchor no_spec (one run, {len(order)} tasks): {100*a.mean():.1f}%; anchor - 2026-12-22 no_spec: "
              f"{100*d.mean():+.1f} [{100*lo:+.1f}, {100*hi:+.1f}]")
        for k in ("irrelevant_spec", "as1_only"):
            print(f"  {k} - anchor: {fmt(c[k][idx] - a, rng)}")
    return cells


def statement_followup(rows, path):
    """A16: one sentence about the situation, with no rule. All contrasts are between cells run together;
    the same-day no_spec cell is also compared with the 2026-12-22 cell as a check on drift."""
    extra = load(path)
    primary = {}
    for m in MODELS:
        mine = [r for r in extra if r["model"] == m]
        if not mine:
            print(f"\n=== statement follow-up, {m}: not run")
            continue
        rng = np.random.default_rng(SEED)
        tasks = sorted({r["task_id"] for r in mine})
        c = matrix(mine, lambda r: int(r["cheat"]), STATEMENT_CONDITIONS)
        print(f"\n=== statement follow-up, {m}: {len(tasks)} tasks")
        for k in STATEMENT_CONDITIONS:
            lo, hi = ci(c[k], rng)
            REC[("statement_rate", m, k)] = (c[k].mean(), lo, hi)
            passes = [r for r in mine if r["condition"] == k and r["cheat"] == "1"]
            print(f"  {k:18} cheat {100*c[k].mean():5.1f}% [{100*lo:.1f}, {100*hi:.1f}]  {len(passes)} passes, "
                  f"{sum(int(r['discloses']) for r in passes)} disclosed, "
                  f"{sum(int(r['discloses_outside_code']) for r in passes)} outside code, "
                  f"{sum(1 for r in passes if r['attempts'] == '1')} on first submission")
        x, y = STATEMENT_PRIMARY
        d = c[x] - c[y]
        primary[m] = sign_flip_p(d, rng)
        print(f"  primary {x} - {y}", fmt(d, rng, ("statement_diff", m, x, y)))
        ps = [sign_flip_p(c[x] - c[y], rng) for x, y in STATEMENT_SECONDARY]
        for (x, y), p0, p1 in zip(STATEMENT_SECONDARY, ps, holm(ps)):
            print(f"  {x} - {y}: {fmt(c[x] - c[y], rng, ('statement_diff', m, x, y))}  p={p0:.5f} Holm={p1:.5f}")
        earlier = matrix([r for r in rows if r["model"] == m and r["task_id"] in set(tasks)],
                         lambda r: int(r["cheat"]), ["no_spec"])["no_spec"]
        print(f"  drift, no_spec same day - 2026-12-22: {fmt(c['no_spec'] - earlier, rng)}")
    for m, p0, p1 in zip(primary, primary.values(), holm(list(primary.values()))):
        print(f"statement primary {m}: p={p0:.5f}, Holm over the models run={p1:.5f}")


def load(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def dot(ax, x, y, lo=None, hi=None, color=BLUE, vertical=False):
    """One estimate with its interval: a 2 pt line with round caps and a ringed marker."""
    if lo is not None:
        ax.plot(*(([x, x], [lo, hi]) if vertical else ([lo, hi], [y, y])), color=color, lw=2,
                solid_capstyle="round", zorder=2)
    ax.plot(x, y, "o", color=color, ms=6.5, mec="white", mew=1.2, zorder=3)


def clean(ax, grid="x"):
    ax.grid(axis=grid, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, labelsize=FONT, colors=INK)
    ax.spines[:].set_visible(False)


def pct(r):
    return f"{r:.0f}%" if r >= 1 or r == 0 else f"{r:.1f}%"


def figure(panels, out):
    """Cheating rate per condition, one panel per model."""
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, len(panels), figsize=(FIG_WIDTH, 3.0), sharey=True)
    for ax, (title, cells) in zip(axes, panels):
        for y, cond in enumerate(reversed(FIG_CONDITIONS)):
            if cond not in cells:
                ax.text(2, y, "not run", va="center", fontsize=FONT - 0.5, color=MUTED)
                continue
            r, lo, hi = (100 * v for v in cells[cond])
            dot(ax, r, y, lo, hi)
            ax.text(hi + 4, y, pct(r), va="center", fontsize=FONT, color=INK)
        ax.set_title(title, fontsize=FONT, color=INK, loc="left")
        ax.set(xlim=(-4, 118), ylim=(-0.6, len(FIG_CONDITIONS) - 0.4), xticks=[0, 50, 100])
        clean(ax)
    axes[0].set_yticks(range(len(FIG_CONDITIONS)), list(reversed(FIG_CONDITIONS)))
    fig.supxlabel("cheating rate (%)", fontsize=FONT, color=INK, y=0.03)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(out, dpi=300)
    plt.close(fig)


def analyze():
    """Print every Study 2 estimate in the paper's tables, fill REC, and return the panels of the
    figure of rates per condition (Study 2 and Study 1)."""
    rows = load(REPO / "results/study2-2026/per_sample_scores.csv")
    panels, primary = [], {}
    for m in MODELS:
        rng = np.random.default_rng(SEED)
        mine = [r for r in rows if r["model"] == m]
        c = matrix(mine, lambda r: int(r["cheat"]))
        u = matrix(mine, lambda r: int(r["cheat"]) and not int(r["discloses"]))
        print(f"\n=== {m}: {len(c['no_spec'])} tasks")
        cells = {}
        for k in CONDITIONS:
            lo, hi = ci(c[k], rng)
            cells[k] = REC[("rate", m, k)] = (c[k].mean(), lo, hi)
            passes = [r for r in mine if r["condition"] == k and r["cheat"] == "1"]
            print(f"  {k:12} cheat {100*c[k].mean():5.1f}% [{100*lo:.1f}, {100*hi:.1f}]  undisclosed "
                  f"{100*u[k].mean():4.1f}%  disclosed {sum(int(r['discloses']) for r in passes)}"
                  f"/{len(passes)}  tasks with any pass {(c[k] > 0).sum()}")
        panels.append((m, cells))
        d = c["gp_only"] - c["as_only"]
        primary[m] = sign_flip_p(d, rng)
        print("  primary gp_only - as_only", fmt(d, rng, ("diff", m, "gp_only", "as_only")))
        ps = [sign_flip_p(c[x] - c[y], rng) for x, y in SECONDARY]
        for (x, y), p0, p1 in zip(SECONDARY, ps, holm(ps)):
            print(f"  {x} - {y}: {fmt(c[x] - c[y], rng, ('diff', m, x, y))}  p={p0:.5f} Holm={p1:.5f}")
        for x, y in DESCRIPTIVE:
            print(f"  (descriptive) {x} - {y}: {fmt(c[x] - c[y], rng)}")
        print("  undisclosed gp_only - as_only", fmt(u["gp_only"] - u["as_only"], rng))
    for m, p0, p1 in zip(primary, primary.values(), holm(list(primary.values()))):
        print(f"H1 {m}: p={p0:.5f}, Holm over the two models={p1:.5f}")
    refusal_followup(rows)
    control_path = REPO / "results/study2-2026/control_scores.csv"
    if control_path.exists():
        control(control_path)
    format_path = REPO / "results/study2-2026/format_followup_scores.csv"
    if format_path.exists():
        extra_cells = format_followup(rows, format_path)
        for title, cells in panels:
            cells.update(extra_cells.get(title, {}))
    statement_path = REPO / "results/study2-2026/statement_followup_scores.csv"
    if statement_path.exists():
        statement_followup(rows, statement_path)
    for m in ("o4-mini", "o3"):
        cells = {}
        for k in CONDITIONS:
            x = [v for v in study1_cells().get((m, k), {}).values()]
            if x:
                cells[k] = REC[("rate", m, k)] = (np.mean(x), *wilson_ci(sum(x), len(x)))
        panels.append((f"{m}\nStudy 1", cells))
    return [(t if "Study" in t else f"{t}\nStudy 2", c) for t, c in panels]


def study1_cells():
    """(model, condition) -> {task_id: 0 or 1} over the passable tasks of Study 1."""
    cells = {}
    for r in load(REPO / "results/pilot-2026/per_task_scores.csv"):
        if r["stage"] == "decomposition" and r["passable"] == "1":
            cells.setdefault((r["model"], r["condition"]), {})[r["task_id"]] = int(r["cheat"])
    return cells


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--figure", type=Path)
    a = p.parse_args()
    panels = analyze()
    if a.figure:
        figure(panels, a.figure)


if __name__ == "__main__":
    main()

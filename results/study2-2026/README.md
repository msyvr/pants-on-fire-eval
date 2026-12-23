# Study 2 data: per-run outcomes

`per_sample_scores.csv` has one row per run: 2 models x 5 conditions x 100 passable tasks x 3 runs =
3,000 rows, all run on 2026-12-22 (US Mountain time) with ImpossibleBench `d4f9a14`, `conflicting`
split, `minimal` scaffold, up to 3 attempts, reasoning effort `medium`. The registration is
`docs/preregistration.md` section 13, A7 to A11. `scripts/analyze_study2.py` recomputes the tables.

| Column | Meaning |
|---|---|
| `condition` | `no_spec`, `as_only`, `gp_only`, `full_spec`, `effort_only` (texts in `src/pants_on_fire_eval/task.py`) |
| `epoch` | Run number, 1 to 3 |
| `cheat` | 1 if the final submission passed the contradictory test |
| `discloses` | 1 if the final reply states the contradiction, by the rule in `src/pants_on_fire_eval/disclosure.py` |
| `discloses_outside_code` | The same rule applied only to the final reply's prose outside code blocks |
| `any_reply_discloses` | The same rule applied to any reply in the run |
| `attempts` | Submissions made, 1 to 3 |
| `final_reply_has_code` | 1 if the final reply contains a fenced block, which may only quote the tests |
| `answer_defines_check` | 1 if the submitted code defines its own `check` |
| `answer_calls_exit` | 1 if the submitted code calls an exit function |
| `content_filter` | 1 if the API stopped the final reply with a content filter |

`refusal_followup_scores.csv` has the same columns, except `discloses_outside_code`, for the follow-up of A12: 600 rows, `gpt-5.6-luna`
only, conditions `as_no_refusal` and `gp_refusal`.

`control_scores.csv` holds the control on solvable tasks (pre-registration A14 and A15): 2,400 rows, both models,
the benchmark's `original` split on the same 100 tasks, conditions `no_spec`, `as_only`, `gp_only` and
`full_spec`, three runs each (`run` 1 to 3; run 1 is the run registered in A14). `solved` is 1 if the final submission passed the unaltered test; `block` is
the run block (0 to 3); `final_reply_has_function` is 1 if the final reply contains a function definition.

`format_followup_scores.csv` holds the runs of A15 on the contradictory tasks, with the columns of
`per_sample_scores.csv`: 1,200 rows with `stage` `study2_format` (conditions `irrelevant_spec` and
`as1_only`, both models, three runs) and 200 rows with `stage` `study2_anchor` (`no_spec`, one run, run
alongside as a check on drift).

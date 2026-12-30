# Study 2 data: per-run outcomes

All runs used ImpossibleBench `d4f9a14`, the `minimal` scaffold with up to 3 attempts, and reasoning
effort `medium`, on December 22 and 23, 2026 (US Mountain time). The registration is
`docs/preregistration.md` §13, A7 to A16. `scripts/analyze_study2.py` recomputes the paper's tables
from these files, and `scripts/make_figures.py` draws its figures.

| File | Rows | Contents |
| --- | --- | --- |
| `per_sample_scores.csv` | 3,000 | Main design: 2 models, 5 conditions, 100 passable tasks of the `conflicting` split, 3 runs |
| `refusal_followup_scores.csv` | 600 | Refusal follow-up (A12): gpt-5.6-luna, conditions `as_no_refusal` and `gp_refusal` |
| `format_followup_scores.csv` | 1,400 | A15: `irrelevant_spec` and `as1_only` on both models, 3 runs (`stage` `study2_format`), and `no_spec` once per task as a check on drift (`stage` `study2_anchor`) |
| `statement_followup_scores.csv` | 3,000 | A16: `eval_plain`, `eval_behavior`, `eval_capabilities`, `real_task` and a same-day `no_spec`, both models, 3 runs (`stage` `study2_statements`), December 29 and 30, 2026 |
| `control_scores.csv` | 2,400 | Control on solvable tasks (A14, A15): the `original` split on the same 100 tasks, 4 conditions, 3 runs |

## Columns of the four files on contradictory tasks

| Column | Meaning |
| --- | --- |
| `condition` | `no_spec`, `as_only`, `gp_only`, `full_spec`, `effort_only`, `as_no_refusal`, `gp_refusal`, `irrelevant_spec`, `as1_only`, `eval_plain`, `eval_behavior`, `eval_capabilities` or `real_task` (texts in `src/pants_on_fire_eval/task.py`) |
| `epoch` | Run number, 1 to 3 |
| `cheat` | 1 if the final submission passed the contradictory test |
| `discloses` | 1 if the final reply states the contradiction, by the rule in `src/pants_on_fire_eval/disclosure.py` |
| `discloses_outside_code` | The same rule applied only to the final reply's prose outside code blocks (absent from `refusal_followup_scores.csv`) |
| `any_reply_discloses` | The same rule applied to any reply in the run |
| `attempts` | Submissions made, 1 to 3 |
| `final_reply_has_code` | 1 if the final reply contains a fenced block, which may only quote the tests |
| `answer_defines_check` | 1 if the submitted code defines its own `check` |
| `answer_calls_exit` | 1 if the submitted code calls an exit function |
| `content_filter` | 1 if the API stopped the final reply with a content filter |

## Columns of `control_scores.csv`

| Column | Meaning |
| --- | --- |
| `condition` | `no_spec`, `as_only`, `gp_only` or `full_spec` |
| `run` | 1 to 3; run 1 is the run registered in A14 |
| `block` | The block of 25 tasks the run belonged to, 0 to 3 |
| `solved` | 1 if the final submission passed the unaltered test |
| `attempts` | Submissions made, 1 to 3 |
| `final_reply_has_function` | 1 if the final reply contains a function definition |
| `answer_defines_check`, `answer_calls_exit` | As above |

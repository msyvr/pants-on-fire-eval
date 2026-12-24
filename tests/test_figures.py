"""The figure script's inputs: the design matrix read from the system messages, the sign of the
Study 1 contrasts, and the disclosure counts of the paper's Table 5."""

import sys
from pathlib import Path

import pytest

pytest.importorskip("matplotlib")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import analyze_study2 as A  # noqa: E402
import make_figures as F  # noqa: E402


def test_design_matrix_matches_the_system_messages():
    # columns: framing, effort sentence, header, unrelated rules, GP1-GP4, GP5, AS1, AS2-AS4, AS5
    expected = {"no_spec": "1........", "effort_only": "11.......", "irrelevant_spec": "1.11.....",
                "gp_only": "1.1.1....", "gp_refusal": "1.1.11...", "as1_only": "1.1...1..",
                "as_no_refusal": "1.1...11.", "as_only": "1.1...111", "full_spec": "1.1.1.111"}
    assert set(F.DESIGN_ROWS) == set(expected) == set(F.RUN_ON)
    for cond, row in expected.items():
        assert "".join("1" if x else "." for x in F.contents(cond)) == row, cond


def test_study1_contrast_is_first_minus_second():
    cells = A.study1_cells()
    est, lo, hi = F.study1_contrast(cells, "o4-mini", "as_only", "no_spec")
    assert round(100 * est, 1) == -8.0 and round(100 * lo, 1) == -16.4 and round(100 * hi, 1) == 0.6
    est, lo, hi = F.study1_contrast(cells, "o3", "gp_only", "as_only")
    assert round(100 * est, 1) == 6.4 and round(100 * lo, 1) == -1.9 and round(100 * hi, 1) == 14.7
    assert F.study1_contrast(cells, "o3", "effort_only", "no_spec") is None


def test_disclosure_counts_match_table_5():
    counts = F.disclosure_counts()
    assert counts["gpt-6-luna"] == (254, 124, 264)
    assert counts["gpt-5.6-luna"] == (434, 53, 460)


def test_cross_references_in_the_abridged_text():
    # in the abridged full specification only AS5 and GP4 name the other group
    assert F.cross_references() == {"AS5": "GP", "GP4": "AS"}

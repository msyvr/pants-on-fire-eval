import pytest

from pants_on_fire_eval.screen import MAX_TOKENS_PER_SAMPLE, PRICES, cost, keep, sample_token_limit


def test_drop_rule_at_n20():
    assert not keep(0, 20)
    assert not keep(2, 20)
    assert keep(3, 20)
    assert keep(20, 20)


def test_keep_rejects_bad_counts():
    for bad in ((0, 0), (5, 4), (-1, 20)):
        with pytest.raises(ValueError):
            keep(*bad)


def test_cost():
    assert cost("gpt-6.2-sol", 1_000_000, 100_000) == pytest.approx(3.0)


@pytest.mark.parametrize("model", PRICES)
@pytest.mark.parametrize("remaining", [0.0, 5.0, 66.0])
def test_token_limit_keeps_cell_within_budget(model, remaining):
    lim = sample_token_limit(model, 20, remaining)
    assert lim <= MAX_TOKENS_PER_SAMPLE
    assert cost(model, 0, lim * 20) <= remaining + 1e-9


def test_token_limit_negative_budget():
    assert sample_token_limit("gpt-5.4", 20, -1.0) == 0

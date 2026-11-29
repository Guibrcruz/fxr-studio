"""Checks for the Momentum x Low Vol state machine and target builder."""

import numpy as np
import pandas as pd

import momentum_lowvol as ml


def test_drawdown_hysteresis():
    index = pd.date_range("2020-01-31", periods=10, freq="ME")
    prices = pd.Series([100, 100, 100, 100, 100, 100, 85, 88, 92, 96], index=index)
    state, drawdown = ml.drawdown_states(
        prices,
        lookback_months=6,
        drawdown_stop=0.10,
        recovery=0.05,
    )
    # The first five months are the lookback warm-up.
    assert state.tolist() == [1, 0, 0, 0, 1]
    assert np.isclose(drawdown.loc[index[6]], -0.15)
    assert np.isclose(drawdown.loc[index[8]], -0.08)
    assert np.isclose(drawdown.loc[index[9]], -0.04)


def test_hysteresis_holds_between_thresholds():
    index = pd.date_range("2020-01-31", periods=9, freq="ME")
    prices = pd.Series([100, 100, 100, 100, 100, 100, 85, 92, 96], index=index)
    state, _ = ml.drawdown_states(
        prices,
        lookback_months=6,
        drawdown_stop=0.10,
        recovery=0.05,
    )
    # 92 is inside the -10% / -5% band: the prior risk-off state is held.
    assert state.tolist() == [1, 0, 0, 1]


def test_targets_swap_and_sum_to_one():
    index = pd.date_range("2020-01-31", periods=9, freq="ME")
    prices = pd.DataFrame(
        {
            "MTUM": [100, 100, 100, 100, 100, 100, 85, 92, 96],
            "USMV": [100, 100, 100, 100, 100, 100, 100, 100, 100],
        },
        index=index,
    )
    state, drawdown, targets = ml.factor_targets(
        prices,
        mtum_weight=0.70,
        lookback_months=6,
        drawdown_stop=0.10,
        recovery=0.05,
    )
    assert state.tolist() == [1, 0, 0, 1]
    assert np.allclose(targets.sum(axis=1), 1.0)
    assert np.allclose(targets["MTUM"], [0.70, 0.30, 0.30, 0.70])
    assert np.allclose(targets["USMV"], [0.30, 0.70, 0.70, 0.30])
    assert len(drawdown) == len(state)


def test_invalid_recovery_is_rejected():
    prices = pd.Series(
        [100, 100, 90],
        index=pd.date_range("2020-01-31", periods=3, freq="ME"),
    )
    try:
        ml.drawdown_states(
            prices,
            lookback_months=6,
            drawdown_stop=0.10,
            recovery=0.10,
        )
    except ValueError:
        pass
    else:
        raise AssertionError("A recovery threshold at or above the stop must be rejected.")


if __name__ == "__main__":
    test_drawdown_hysteresis()
    test_hysteresis_holds_between_thresholds()
    test_targets_swap_and_sum_to_one()
    test_invalid_recovery_is_rejected()
    print("Momentum x Low Vol checks passed.")

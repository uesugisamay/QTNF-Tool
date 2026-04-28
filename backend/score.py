"""
QTNF Tool — Sections 11 & 12: Composite Score, Decision, Signal Type.

Base = 0.35×Corr + 0.30×Reg + 0.25×Deriv + 0.10×Mom
Composite = clamp(Base + MTF_Adj, 0, 100)

Decision:
  85–100 → STRONG       (full size 1.0% risk)
  70–84  → VALID        (reduced 0.75% risk)
  50–69  → NO TRADE     (state which sub-score failed)
  0–49   → NO TRADE

Signal Confirmation:
  After each candle:
    IF direction unchanged AND score > 70 → confirmed_for += 1
    ELSE → confirmed_for = 0
  entry_allowed = (confirmed_for >= 2)

Signal Expiry:
  IF candles_since_btc_event > 3 → EXPIRE → SIGNAL_EXPIRED
"""

from constants import (
    SCORE_STRONG,
    SCORE_VALID,
    SIGNAL_CONFIRM_CANDLES,
    WEIGHT_CORRELATION,
    WEIGHT_DERIVATIVES,
    WEIGHT_MOMENTUM,
    WEIGHT_REGIME,
)
from qtnf_types import (
    Decision,
    Direction,
    MtfResult,
    Regime,
    ScoreBreakdown,
    SignalType,
)


def composite_score(
    correlation: float,
    regime: float,
    derivatives: float,
    momentum: float,
    mtf_adjustment: float,
) -> ScoreBreakdown:
    base = (
        WEIGHT_CORRELATION * correlation
        + WEIGHT_REGIME * regime
        + WEIGHT_DERIVATIVES * derivatives
        + WEIGHT_MOMENTUM * momentum
    )
    composite = max(0.0, min(100.0, base + mtf_adjustment))
    return ScoreBreakdown(
        correlation=correlation,
        regime=regime,
        derivatives=derivatives,
        momentum=momentum,
        mtf_adjustment=mtf_adjustment,
        composite=composite,
    )


def decide(score: float, direction: Direction) -> Decision:
    if direction == Direction.NoTrade or score < SCORE_VALID:
        return Decision.NoTrade
    if score >= SCORE_STRONG:
        return Decision.StrongLong if direction == Direction.Long else Decision.StrongShort
    return Decision.Long if direction == Direction.Long else Decision.Short


def update_signal_confirmation(
    last_direction: Direction,
    new_direction: Direction,
    new_score: float,
    confirmed_for: int,
) -> tuple[int, bool]:
    """Returns (new_confirmed_for, entry_allowed)."""
    if (
        new_direction != Direction.NoTrade
        and new_direction == last_direction
        and new_score > SCORE_VALID
    ):
        new_confirmed = confirmed_for + 1
    else:
        new_confirmed = 0
    entry_allowed = new_confirmed >= SIGNAL_CONFIRM_CANDLES
    return (new_confirmed, entry_allowed)


# ── Section 12: Signal Type classifier ────────────────────────

def classify_signal_type(
    direction: Direction,
    btc_direction: str | None,
    regime: Regime,
    funding_rate: float,
    long_short_ratio: float,
    oi_change: float,
    liq_spike: float,
    correlation_score: float,
    composite: float,
) -> SignalType:
    """Determines TREND_LONG / TREND_SHORT / SQUEEZE_LONG / SQUEEZE_SHORT / NONE."""
    if composite <= SCORE_VALID or direction == Direction.NoTrade:
        return SignalType.Nothing

    trending_or_breakout = regime in (Regime.Trending, Regime.Breakout)

    # SQUEEZE first (more specific conditions)
    if (
        direction == Direction.Long
        and btc_direction == "UP"
        and funding_rate < -0.0005
        and long_short_ratio < 0.7
        and liq_spike > 2.0
    ):
        return SignalType.SqueezeLong
    if (
        direction == Direction.Short
        and btc_direction == "DOWN"
        and funding_rate > 0.0005
        and long_short_ratio > 1.5
        and liq_spike > 2.0
    ):
        return SignalType.SqueezeShort

    # TREND
    if (
        direction == Direction.Long
        and btc_direction == "UP"
        and trending_or_breakout
        and oi_change > 0.03
        and funding_rate < 0.0003
        and correlation_score > 65
    ):
        return SignalType.TrendLong
    if (
        direction == Direction.Short
        and btc_direction == "DOWN"
        and trending_or_breakout
        and oi_change > 0.03
        and funding_rate > 0.0003
        and correlation_score > 65
    ):
        return SignalType.TrendShort

    return SignalType.Nothing

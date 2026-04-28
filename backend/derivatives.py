"""
QTNF Tool — Section 08: Derivatives Engine + Score.

Score starts at 50 (neutral).

LONG direction:
  funding < −0.05%        → +20
  funding −0.05% to 0     → +10
  OI_change > 0.03        → +15
  OI_change 0 to 0.03     → +7
  L/S ratio < 0.7         → +15
  LiqSpike > 3.0          → −10

SHORT direction:
  funding > +0.05%        → +20
  funding 0 to +0.05%     → +10
  OI_change > 0.03        → +15      (any direction OI rise = participation)
  OI_change 0 to 0.03     → +7
  L/S ratio > 1.5         → +15
  LiqSpike > 3.0          → −10

Derivatives Score = clamp(total, 0, 100)

Coins in NO_FUTURES_DATA → return 50 + flag NO_FUTURES_DATA.
"""

from constants import LIQ_SPIKE_PENALTY_THRESHOLD, NO_FUTURES_DATA
from qtnf_types import (
    DerivativesData,
    DerivativesDetailExt,
    Direction,
)


def compute_derivatives_score(
    coin: str,
    direction: Direction,
    data: DerivativesData,
) -> tuple[float, list[str], DerivativesDetailExt]:
    """Returns (score [0..100], flags, detail)."""
    flags: list[str] = []
    detail = DerivativesDetailExt(
        funding_rate=data.funding_rate,
        oi_change=data.oi_change,
        long_short_ratio=data.long_short_ratio,
        liq_spike=data.liq_spike,
    )

    if coin in NO_FUTURES_DATA:
        flags.append("NO_FUTURES_DATA")
        return (50.0, flags, detail)

    if direction == Direction.NoTrade:
        # Without a directional hypothesis the score is neutral.
        return (50.0, flags, detail)

    score = 50.0
    f = data.funding_rate
    oi = data.oi_change
    lsr = data.long_short_ratio
    liq = data.liq_spike

    if direction == Direction.Long:
        if f < -0.0005:                # < −0.05 %
            score += 20
        elif -0.0005 <= f <= 0:        # −0.05 % to 0
            score += 10

        if oi > 0.03:
            score += 15
        elif 0 < oi <= 0.03:
            score += 7

        if lsr < 0.7:
            score += 15

    elif direction == Direction.Short:
        if f > 0.0005:                 # > +0.05 %
            score += 20
        elif 0 <= f <= 0.0005:
            score += 10

        if oi > 0.03:
            score += 15
        elif 0 < oi <= 0.03:
            score += 7

        if lsr > 1.5:
            score += 15

    if liq > LIQ_SPIKE_PENALTY_THRESHOLD:
        score -= 10

    return (max(0.0, min(100.0, score)), flags, detail)

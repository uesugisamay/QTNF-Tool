"""
QTNF Tool — Multi-timeframe confluence (5m vs 15m vs 1h).

NOTE: Core logic to be filled in from spec.
"""

from qtnf_types import Candle, Direction, MtfResult


def compute_mtf(
    candles_5m: list[Candle],
    candles_15m: list[Candle],
    candles_1h: list[Candle],
    direction_5m: Direction,
) -> tuple[MtfResult, float]:
    """
    Returns (mtf_result, mtf_adjustment_score).
    """
    # TODO: fill in from spec — placeholder
    return (MtfResult.Weak, 0.0)

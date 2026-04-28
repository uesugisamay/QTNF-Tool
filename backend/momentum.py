"""
QTNF Tool — Momentum indicators: VWAP, RSI, MACD, swing structure.

NOTE: Core logic to be filled in from spec.
"""

from qtnf_types import Candle, Direction


def compute_momentum_score(candles: list[Candle]) -> tuple[float, Direction, dict]:
    """
    Returns (score [0..100], direction, indicator_breakdown).
    indicator_breakdown contains rsi, macd_hist, vwap, swing info for UI.
    """
    # TODO: fill in from spec — placeholder
    return (50.0, Direction.NoTrade, {"rsi": 50.0, "macd_hist": 0.0, "vwap": 0.0})

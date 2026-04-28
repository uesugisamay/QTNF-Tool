"""
QTNF Tool — Regime classification (Trending / Breakout / HighVolatility / Sideways).
Uses ADX and Bollinger Band width.

NOTE: Core logic to be filled in from spec.
"""

from qtnf_types import Candle, Regime


def classify_regime(candles: list[Candle]) -> tuple[Regime, int, float]:
    """
    Returns (regime, regime_candles_held, regime_score [0..100]).
    """
    # TODO: fill in from spec — placeholder
    return (Regime.Sideways, 0, 50.0)

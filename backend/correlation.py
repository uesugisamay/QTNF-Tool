"""
QTNF Tool — Pearson correlation, lag detection, stability scoring.

NOTE: Core logic to be filled in from spec.
"""

from collections import deque

from qtnf_types import Candle


def compute_correlation_score(
    btc_candles: list[Candle],
    coin_candles: list[Candle],
    rho_history: deque,
) -> float:
    """
    Returns correlation score [0..100].
    Computes ρ over last 50 candles, tracks ρ_mean / ρ_std over last 20 windows.
    """
    # TODO: fill in from spec — placeholder
    return 50.0

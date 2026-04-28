"""
QTNF Tool — ATR-based stops, position sizing, RR ratio.

NOTE: Core logic to be filled in from spec.
"""

from qtnf_types import Candle, Direction, TradeLevels


def compute_trade_levels(
    candles: list[Candle],
    direction: Direction,
) -> TradeLevels | None:
    """
    Returns TradeLevels or None if no valid trade.
    """
    # TODO: fill in from spec — placeholder
    if direction == Direction.NoTrade or len(candles) < 14:
        return None
    last = candles[-1].close
    return TradeLevels(
        entry_low=last,
        entry_high=last,
        stop_loss=last,
        tp1=last,
        tp2=last,
        atr=0.0,
        rr_ratio=0.0,
    )

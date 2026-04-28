"""
QTNF Tool — BTC event detection.
Detects significant % moves on BTC 5m close.

NOTE: Core logic to be filled in from spec.
"""

from qtnf_types import Candle


def detect_btc_event(candles: list[Candle]) -> tuple[bool, str | None, float | None]:
    """
    Returns (event_triggered, direction, magnitude_pct).
    direction: "Up" | "Down" | None
    magnitude_pct: % move on the latest closed 5m candle
    """
    # TODO: fill in from spec — placeholder no-op
    if len(candles) < 2:
        return (False, None, None)
    return (False, None, None)

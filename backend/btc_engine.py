"""
QTNF Tool — Section 03: BTC Event Engine.

Every signal starts with a BTC event. No BTC event = pipeline STOPS.

  r_BTC = (BTC_now - BTC_prev_candle) / BTC_prev_candle
  Event = TRUE if |r_BTC| > θ        (θ varies by timeframe — Section 03)
  direction = UP (r_BTC > 0) | DOWN (r_BTC < 0)
  magnitude = |r_BTC| / θ
"""

from constants import THETA_BY_TF, DEFAULT_THETA
from qtnf_types import Candle


def detect_btc_event(
    candles: list[Candle],
    timeframe: str = "5m",
) -> tuple[bool, str | None, float | None, float, float]:
    """
    Returns (event_triggered, direction, magnitude_in_theta_units,
             r_btc_pct, theta_used).

    direction: "UP" | "DOWN" | None
    magnitude_in_theta_units: |r_BTC| / θ  (1.0=min, 2.0=strong, 3.0+=extreme)
    r_btc_pct: r_BTC expressed as percent
    theta_used: θ for the timeframe
    """
    theta = THETA_BY_TF.get(timeframe, DEFAULT_THETA)

    if len(candles) < 2:
        return (False, None, None, 0.0, theta)

    prev = candles[-2].close
    now = candles[-1].close
    if prev <= 0:
        return (False, None, None, 0.0, theta)

    r_btc = (now - prev) / prev
    triggered = abs(r_btc) > theta

    if not triggered:
        return (False, None, None, r_btc * 100.0, theta)

    direction = "UP" if r_btc > 0 else "DOWN"
    magnitude = abs(r_btc) / theta
    return (True, direction, magnitude, r_btc * 100.0, theta)

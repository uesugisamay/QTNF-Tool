"""
QTNF Tool — Section 13: False Signal Filter.

SKIP coin if ANY of these are true:
  - Session = NY_LONDON_CROSS or OFF_HOURS  → OFF_HOURS_SESSION
  - Spread > 3 × average spread             → WIDE_SPREAD
  - Data feed disconnected recently         → GAP_PERIOD
  - Regime = SIDEWAYS                       → SIDEWAYS_REGIME
  - Correlation breakdown detected          → CORRELATION_BREAKDOWN
  - MTF result = FAILED                     → MTF_FAILED
  - Major news active (±30 min)             → MAJOR_NEWS_ACTIVE
"""

from datetime import datetime, timezone

from constants import WIDE_SPREAD_COINS
from qtnf_types import Candle, MtfResult, Regime, Session


def gap_period(candles: list[Candle], tf_seconds: int) -> bool:
    """Last candle older than 2× period = stale → GAP_PERIOD."""
    if not candles:
        return True
    last_ms = candles[-1].open_time
    last_dt = datetime.fromtimestamp(last_ms / 1000.0, tz=timezone.utc)
    age = (datetime.now(timezone.utc) - last_dt).total_seconds()
    return age > 2 * tf_seconds


def collect_false_signal_flags(
    coin: str,
    session: Session,
    regime: Regime,
    mtf_result: MtfResult,
    correlation_flags: list[str],
    candles: list[Candle],
    tf_seconds: int,
    major_news_active: bool = False,
) -> list[str]:
    flags: list[str] = []
    if session in (Session.NyLondonCross, Session.OffHours):
        flags.append("OFF_HOURS_SESSION")
    if coin in WIDE_SPREAD_COINS:
        flags.append("WIDE_SPREAD")
    if gap_period(candles, tf_seconds):
        flags.append("GAP_PERIOD")
    if regime == Regime.Sideways:
        flags.append("SIDEWAYS_REGIME")
    if "CORRELATION_BREAKDOWN" in correlation_flags:
        flags.append("CORRELATION_BREAKDOWN")
    if mtf_result == MtfResult.Failed:
        flags.append("MTF_FAILED")
    if major_news_active:
        flags.append("MAJOR_NEWS_ACTIVE")
    return flags


def is_blocking(flag: str) -> bool:
    """These flags cause the coin to be SKIPPED entirely."""
    return flag in {
        "OFF_HOURS_SESSION",
        "GAP_PERIOD",
        "SIDEWAYS_REGIME",
        "CORRELATION_BREAKDOWN",
        "MTF_FAILED",
        "MAJOR_NEWS_ACTIVE",
        "LOW_STABILITY",
    }

"""
QTNF Tool — Section 10: Multi-Timeframe Confluence Engine.

Roles:
  PRIMARY  5m  : signal generation
  CONFIRM  15m : must not oppose primary
  CONTEXT  1h  : structural bias

Alignment rules per higher timeframe (LONG / SHORT):
  ALIGNED if ANY match primary direction:
    - regime is TRENDING/BREAKOUT in same direction
    - RSI on same side of 50 (>50 LONG, <50 SHORT)
    - MACD confirms (line > signal LONG, line < signal SHORT)
    - price above/below VWAP matches direction
  OPPOSED if MAJORITY contradict.
  NEUTRAL if mixed.

Result table:
  15m ALIGNED  + 1h ALIGNED   → CONFIRMED   (+5)
  15m ALIGNED  + 1h NEUTRAL   → CONFIRMED   (+5)
  15m NEUTRAL  + 1h ALIGNED   → WEAK        ( 0)
  15m NEUTRAL  + 1h NEUTRAL   → WEAK        ( 0)
  15m OPPOSED  OR 1h OPPOSED  → FAILED      (−10) + FLAG MTF_FAILED
"""

import numpy as np
import pandas as pd

from constants import (
    MACD_FAST,
    MACD_SIGNAL,
    MACD_SLOW,
    RSI_PERIOD,
    VWAP_WINDOW,
)
from qtnf_types import Candle, Direction, MtfAlignment, MtfDetail, MtfResult, Regime
from momentum import _df, _macd, _rsi, _vwap
from regime import classify_regime


def _alignment(
    candles: list[Candle],
    direction: Direction,
) -> MtfAlignment:
    """Return ALIGNED / OPPOSED / NEUTRAL for this timeframe vs primary direction."""
    if direction == Direction.NoTrade:
        return MtfAlignment.Neutral
    if len(candles) < max(MACD_SLOW + MACD_SIGNAL, RSI_PERIOD + 1, VWAP_WINDOW):
        return MtfAlignment.Neutral

    df = _df(candles)
    close = df["close"]
    price = float(close.iloc[-1])
    vwap = _vwap(df)
    rsi = _rsi(close, RSI_PERIOD)
    macd_line, macd_signal = _macd(close)
    regime, _confirmed, _score, _detail = classify_regime(candles, regime_history=None)

    # Boolean votes: True = aligned, False = opposed
    votes: list[bool] = []

    if direction == Direction.Long:
        votes.append(regime in (Regime.Trending, Regime.Breakout))
        votes.append(rsi > 50)
        votes.append(macd_line > macd_signal)
        votes.append(price > vwap)
    else:  # SHORT
        votes.append(regime in (Regime.Trending, Regime.Breakout))
        votes.append(rsi < 50)
        votes.append(macd_line < macd_signal)
        votes.append(price < vwap)

    # Note: regime alone is direction-agnostic ("trending/breakout in same
    # direction"). We rely on RSI/MACD/VWAP votes to capture directional
    # alignment, and treat regime simply as a structural enabler.
    aligned_count = sum(1 for v in votes if v)

    if aligned_count >= 1 and aligned_count == len(votes):
        return MtfAlignment.Aligned
    if aligned_count >= 3:
        return MtfAlignment.Aligned
    if aligned_count <= 1:
        return MtfAlignment.Opposed
    return MtfAlignment.Neutral


def evaluate_mtf(
    direction: Direction,
    primary_score: float,
    candles_15m: list[Candle],
    candles_1h: list[Candle],
) -> tuple[MtfResult, float, list[str], MtfDetail]:
    """
    Returns (result, adjustment, flags, detail).
    adjustment: +5 / 0 / −10.
    """
    flags: list[str] = []
    detail = MtfDetail(primary_direction=direction, primary_score=primary_score)

    align_15m = _alignment(candles_15m, direction)
    align_1h = _alignment(candles_1h, direction)
    detail.confirm_15m = align_15m
    detail.context_1h = align_1h

    if align_15m == MtfAlignment.Opposed or align_1h == MtfAlignment.Opposed:
        result = MtfResult.Failed
        adj = -10.0
        flags.append("MTF_FAILED")
    elif align_15m == MtfAlignment.Aligned:
        # 1h can be ALIGNED or NEUTRAL → CONFIRMED
        result = MtfResult.Confirmed
        adj = 5.0
    else:
        # 15m NEUTRAL → WEAK regardless of 1h
        result = MtfResult.Weak
        adj = 0.0

    detail.result = result
    detail.adjustment = adj
    return (result, adj, flags, detail)

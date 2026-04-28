"""
QTNF Tool — Section 09: Momentum Score.

Indicators:
  VWAP    : rolling over last 20 candles
  RSI     : 14-period (Wilder's smoothing)
  MACD    : 12/26/9
  Swings  : higher_highs (last 3 swing highs each higher than previous) /
            lower_lows (last 3 swing lows each lower)

Score starts at 50.

LONG:
  price > VWAP            → +20
  RSI 50–70               → +15
  MACD line > MACD signal → +15
  HIGHER_HIGHS            → +10
  RSI ≥ 70                → −15  (overbought)
  RSI < 40                → −10  (weak)

SHORT:
  price < VWAP            → +20
  RSI 30–50               → +15
  MACD line < MACD signal → +15
  LOWER_LOWS              → +10
  RSI ≤ 30                → −15  (oversold)
  RSI > 60                → −10  (strong, against)

Momentum Score = clamp(total, 0, 100)
"""

import numpy as np
import pandas as pd

from constants import (
    MACD_FAST,
    MACD_SIGNAL,
    MACD_SLOW,
    RSI_PERIOD,
    SWING_LOOKBACK,
    VWAP_WINDOW,
)
from qtnf_types import Candle, Direction, MomentumDetail


def _df(candles: list[Candle]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "open": [c.open for c in candles],
            "high": [c.high for c in candles],
            "low": [c.low for c in candles],
            "close": [c.close for c in candles],
            "volume": [c.volume for c in candles],
        }
    )


def _rsi(close: pd.Series, period: int = 14) -> float:
    if len(close) < period + 1:
        return 50.0
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    val = rsi.iloc[-1]
    return 50.0 if pd.isna(val) else float(val)


def _macd(close: pd.Series) -> tuple[float, float]:
    if len(close) < MACD_SLOW + MACD_SIGNAL:
        return 0.0, 0.0
    ema_fast = close.ewm(span=MACD_FAST, adjust=False).mean()
    ema_slow = close.ewm(span=MACD_SLOW, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    macd_signal = macd_line.ewm(span=MACD_SIGNAL, adjust=False).mean()
    return float(macd_line.iloc[-1]), float(macd_signal.iloc[-1])


def _vwap(df: pd.DataFrame, window: int = VWAP_WINDOW) -> float:
    if len(df) < window:
        window = len(df)
    if window <= 0:
        return 0.0
    typical = (df["high"] + df["low"] + df["close"]) / 3.0
    pv = typical * df["volume"]
    pv_sum = pv.tail(window).sum()
    v_sum = df["volume"].tail(window).sum()
    if v_sum <= 0:
        return float(df["close"].iloc[-1])
    return float(pv_sum / v_sum)


def _detect_swings(df: pd.DataFrame, lookback: int = SWING_LOOKBACK) -> tuple[bool, bool]:
    """Returns (higher_highs, lower_lows). Uses 3 nearest pivot points."""
    if len(df) < 7:
        return (False, False)
    seg = df.tail(lookback).reset_index(drop=True)
    highs = seg["high"].values
    lows = seg["low"].values

    swing_highs: list[float] = []
    swing_lows: list[float] = []
    for i in range(1, len(seg) - 1):
        if highs[i] > highs[i - 1] and highs[i] > highs[i + 1]:
            swing_highs.append(float(highs[i]))
        if lows[i] < lows[i - 1] and lows[i] < lows[i + 1]:
            swing_lows.append(float(lows[i]))

    higher_highs = (
        len(swing_highs) >= 3
        and swing_highs[-1] > swing_highs[-2] > swing_highs[-3]
    )
    lower_lows = (
        len(swing_lows) >= 3
        and swing_lows[-1] < swing_lows[-2] < swing_lows[-3]
    )
    return (higher_highs, lower_lows)


def compute_momentum_score(
    candles: list[Candle],
    direction: Direction,
) -> tuple[float, MomentumDetail]:
    """Returns (score [0..100], detail)."""
    detail = MomentumDetail()

    if len(candles) < max(MACD_SLOW + MACD_SIGNAL, RSI_PERIOD + 1, VWAP_WINDOW):
        detail.price = candles[-1].close if candles else 0.0
        return (50.0, detail)

    df = _df(candles)
    close = df["close"]
    price = float(close.iloc[-1])
    vwap = _vwap(df)
    rsi = _rsi(close, RSI_PERIOD)
    macd_line, macd_signal = _macd(close)
    higher_highs, lower_lows = _detect_swings(df)

    above_vwap = price > vwap
    macd_bullish = macd_line > macd_signal

    detail.price = price
    detail.vwap = vwap
    detail.above_vwap = above_vwap
    detail.rsi = rsi
    detail.macd_line = macd_line
    detail.macd_signal_line = macd_signal
    detail.macd_bullish = macd_bullish
    detail.higher_highs = higher_highs
    detail.lower_lows = lower_lows

    if direction == Direction.NoTrade:
        return (50.0, detail)

    score = 50.0
    if direction == Direction.Long:
        if above_vwap:
            score += 20
        if 50 <= rsi <= 70:
            score += 15
        if macd_bullish:
            score += 15
        if higher_highs:
            score += 10
        if rsi >= 70:
            score -= 15
        if rsi < 40:
            score -= 10
    elif direction == Direction.Short:
        if not above_vwap:
            score += 20
        if 30 <= rsi <= 50:
            score += 15
        if not macd_bullish:
            score += 15
        if lower_lows:
            score += 10
        if rsi <= 30:
            score -= 15
        if rsi > 60:
            score -= 10

    return (max(0.0, min(100.0, score)), detail)

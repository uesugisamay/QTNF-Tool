"""
QTNF Tool — Section 06: Regime Engine + Score.

Inputs:
  σ           = std(r_BTC, last 20 candles)
  σ_mean      = mean(σ over last 5 windows of 20 candles each)   [v2 ambiguity]
  Trend       = (price_now − price_50_ago) / 50
  VolumeRatio = current_volume / avg_volume(last 20)

Classification (priority order):
  σ > 2.0 × σ_mean                                              → HIGH_VOLATILITY
  VolumeRatio > 2.0 AND |Trend| > 0.001 AND σ > 1.2 × σ_mean    → BREAKOUT
  |Trend| > 0.001 AND σ < 1.5 × σ_mean                          → TRENDING
  Otherwise                                                      → SIDEWAYS

Confirmation: regime must hold ≥3 consecutive candles before trading.

Score:
  TRENDING        → base 80
  BREAKOUT        → base 65
  HIGH_VOLATILITY → base 35
  SIDEWAYS        → 0  (pipeline STOPS on this)
  + bonus = min(candles_confirmed × 5, 20)
"""

from collections import deque

import numpy as np

from constants import (
    BREAKOUT_SIGMA_MULT,
    BREAKOUT_TREND_MIN,
    BREAKOUT_VOL_MULT,
    HIGH_VOL_MULT,
    REGIME_TREND_LOOKBACK,
    SIGMA_MEAN_WINDOWS,
    SIGMA_WINDOW,
    TRENDING_SIGMA_MULT,
    TRENDING_TREND_MIN,
    VOLUME_AVG_WINDOW,
)
from qtnf_types import Candle, Regime, RegimeDetail


def _returns(candles: list[Candle]) -> np.ndarray:
    closes = np.array([c.close for c in candles], dtype=float)
    if len(closes) < 2:
        return np.array([])
    return np.diff(closes) / closes[:-1]


def _classify(
    sigma: float,
    sigma_mean: float,
    trend_abs: float,
    vol_ratio: float,
) -> Regime:
    if sigma_mean <= 0:
        return Regime.Sideways
    if sigma > HIGH_VOL_MULT * sigma_mean:
        return Regime.HighVolatility
    if (
        vol_ratio > BREAKOUT_VOL_MULT
        and trend_abs > BREAKOUT_TREND_MIN
        and sigma > BREAKOUT_SIGMA_MULT * sigma_mean
    ):
        return Regime.Breakout
    if trend_abs > TRENDING_TREND_MIN and sigma < TRENDING_SIGMA_MULT * sigma_mean:
        return Regime.Trending
    return Regime.Sideways


def classify_regime(
    candles: list[Candle],
    regime_history: deque | None = None,
) -> tuple[Regime, int, float, RegimeDetail]:
    """
    Returns (regime, confirmed_candles, regime_score, detail).
    If regime_history is provided, it is mutated and used to count
    consecutive identical regimes (confirmation).
    """
    detail = RegimeDetail()

    if len(candles) < REGIME_TREND_LOOKBACK + 1:
        if regime_history is not None:
            regime_history.append(Regime.Sideways)
        return (Regime.Sideways, 0, 0.0, detail)

    rets = _returns(candles)

    # σ over last 20 returns
    if len(rets) < SIGMA_WINDOW:
        sigma = 0.0
    else:
        sigma = float(np.std(rets[-SIGMA_WINDOW:], ddof=0))

    # σ_mean: mean σ over last 5 windows of 20 candles each (= last 100 returns,
    # split into 5 non-overlapping windows of 20, take their stds and average)
    sigma_values: list[float] = []
    needed = SIGMA_WINDOW * SIGMA_MEAN_WINDOWS  # 100
    if len(rets) >= needed:
        block = rets[-needed:]
        for i in range(SIGMA_MEAN_WINDOWS):
            seg = block[i * SIGMA_WINDOW : (i + 1) * SIGMA_WINDOW]
            sigma_values.append(float(np.std(seg, ddof=0)))
        sigma_mean = float(np.mean(sigma_values))
    else:
        # not enough history — use σ itself as a fallback baseline
        sigma_mean = sigma if sigma > 0 else 1e-9

    # Trend: (price_now − price_50_ago) / 50, normalised to a per-candle return
    # so the threshold 0.001 is comparable to a per-candle %.
    closes = np.array([c.close for c in candles], dtype=float)
    if closes[-(REGIME_TREND_LOOKBACK + 1)] > 0:
        trend = (closes[-1] - closes[-(REGIME_TREND_LOOKBACK + 1)]) / (
            REGIME_TREND_LOOKBACK * closes[-(REGIME_TREND_LOOKBACK + 1)]
        )
    else:
        trend = 0.0

    # VolumeRatio
    volumes = [c.volume for c in candles]
    if len(volumes) >= VOLUME_AVG_WINDOW + 1:
        avg_vol = float(np.mean(volumes[-(VOLUME_AVG_WINDOW + 1) : -1]))
        cur_vol = volumes[-1]
        vol_ratio = cur_vol / avg_vol if avg_vol > 0 else 0.0
    else:
        vol_ratio = 1.0

    regime = _classify(sigma, sigma_mean, abs(trend), vol_ratio)

    # Track consecutive confirmation
    if regime_history is not None:
        regime_history.append(regime)
        confirmed = 0
        for r in reversed(regime_history):
            if r == regime:
                confirmed += 1
            else:
                break
    else:
        confirmed = 1

    # Score (Section 06)
    if regime == Regime.Trending:
        base = 80.0
    elif regime == Regime.Breakout:
        base = 65.0
    elif regime == Regime.HighVolatility:
        base = 35.0
    else:
        base = 0.0

    bonus = min(confirmed * 5.0, 20.0)
    score = base + bonus if base > 0 else 0.0

    detail.regime = regime
    detail.confirmed_candles = confirmed
    detail.sigma = sigma
    detail.sigma_mean = sigma_mean
    detail.trend = trend
    detail.volume_ratio = vol_ratio

    return (regime, confirmed, score, detail)

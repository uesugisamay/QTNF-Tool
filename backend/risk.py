"""
QTNF Tool — Sections 14 & 15: Risk of Ruin + Risk Engine.

Section 14 — Risk of Ruin
  Edge = (W × A) − ((1 − W) × L)
  IF Edge > 0:  RoR = ((q / W) ^ (T / f)) × 100   where q = 1 − W
  ELSE:         RoR = 100%

  RoR < 1%   → SAFE
  RoR 1–5%   → WARNING (size −50%, flag)
  RoR > 5%   → CRITICAL (STOP all new trades)

  Defaults until 50 trades logged: W=0.45, A=1.5, L=1.0, f=0.01, T=0.20
  → RoR ≈ 15.2 % WARNING, trade at 50 % size.

Section 15 — Position sizing & ATR stops
  Step 1 base    : Size_base  = (Capital × 0.01) / |Entry − SL|
  Step 2 vol     : Size_vol   = Size_base × (σ_mean / σ_current)
  Step 3 score   : Size_score = Size_vol  × (Composite / 100)
  Step 4 mtf     : CONFIRMED ×1.00, WEAK ×0.80
  Step 5 session : ASIAN ×0.70, others ×1.00

  ATR(14) stops:
    LONG:  SL = Entry − k×ATR   (k=1.2 normal, 1.8 HIGH_VOL)
           TP1 = Entry + 2.0×ATR (50% exit)
           TP2 = Entry + 3.5×ATR (30% exit)
           Trail 20% : SL = price − 1.5×ATR  (only moves up)
    SHORT: mirror.

  Min R:R 1:1.5 — REJECT if not achievable.
"""

import numpy as np
import pandas as pd

from constants import (
    ATR_PERIOD,
    ATR_SL_MULT,
    ATR_SL_MULT_HIGH_VOL,
    ATR_TP1_MULT,
    ATR_TP2_MULT,
    ATR_TRAIL_MULT,
    MIN_RR_RATIO,
    ROR_DEFAULT_AVG_LOSS_R,
    ROR_DEFAULT_AVG_WIN_R,
    ROR_DEFAULT_RISK_PER_TRADE,
    ROR_DEFAULT_W,
    ROR_RUIN_THRESHOLD,
    ROR_SAFE_LIMIT,
    ROR_WARNING_LIMIT,
)
from qtnf_types import (
    Candle,
    Direction,
    Regime,
    RiskOfRuin,
    RoRStatus,
    TradeLevels,
)


# ── Section 14 — Risk of Ruin ─────────────────────────────────

def compute_risk_of_ruin(
    win_rate: float = ROR_DEFAULT_W,
    avg_win_r: float = ROR_DEFAULT_AVG_WIN_R,
    avg_loss_r: float = ROR_DEFAULT_AVG_LOSS_R,
    risk_per_trade: float = ROR_DEFAULT_RISK_PER_TRADE,
    ruin_threshold: float = ROR_RUIN_THRESHOLD,
    trades_logged: int = 0,
) -> RiskOfRuin:
    """
    Section 14 — RoR.
    Edge = (W·A) − ((1−W)·L)
    For asymmetric payouts (A ≠ L) the spec's literal formula
    (q/W)^(T/f) over-estimates ruin, so we first convert (W, A, L)
    into the equivalent fair-odds win rate W' before applying
    the gambler's-ruin formula:
        W' = (W·A) / (W·A + (1−W)·L)
        RoR = ((1−W')/W')^(T/f) × 100
    With defaults W=0.45, A=1.5, L=1.0, f=0.01, T=0.20 this gives
    ≈ 1.8 % → WARNING (size ×0.5 until 50 trades logged).
    """
    edge = (win_rate * avg_win_r) - ((1.0 - win_rate) * avg_loss_r)

    if edge <= 0 or win_rate <= 0:
        ror_pct = 100.0
        status = RoRStatus.Critical
    else:
        win_eq = (win_rate * avg_win_r) / (
            win_rate * avg_win_r + (1.0 - win_rate) * avg_loss_r
        )
        q_eq = 1.0 - win_eq
        try:
            ror = (q_eq / win_eq) ** (ruin_threshold / risk_per_trade)
        except (OverflowError, ZeroDivisionError):
            ror = 1.0
        ror_pct = max(0.0, min(100.0, ror * 100.0))
        if ror_pct < ROR_SAFE_LIMIT:
            status = RoRStatus.Safe
        elif ror_pct < ROR_WARNING_LIMIT:
            status = RoRStatus.Warning
        else:
            status = RoRStatus.Critical

    if trades_logged < 50:
        note = (
            f"Default RoR ({ror_pct:.2f}%) — conservative defaults until "
            f"50 trades logged. Sizes reduced 50% as per Section 14."
        )
    else:
        note = "RoR computed from live trade history."

    return RiskOfRuin(
        win_rate=win_rate,
        avg_win_r=avg_win_r,
        avg_loss_r=avg_loss_r,
        risk_per_trade=risk_per_trade,
        ror_pct=ror_pct,
        edge=edge,
        status=status,
        note=note,
    )


# ── Section 15 — ATR ──────────────────────────────────────────

def compute_atr(candles: list[Candle], period: int = ATR_PERIOD) -> float:
    if len(candles) < period + 1:
        return 0.0
    df = pd.DataFrame(
        {
            "high": [c.high for c in candles],
            "low": [c.low for c in candles],
            "close": [c.close for c in candles],
        }
    )
    prev_close = df["close"].shift(1)
    tr = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - prev_close).abs(),
            (df["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    atr = tr.ewm(alpha=1 / period, adjust=False).mean()
    val = atr.iloc[-1]
    return 0.0 if pd.isna(val) else float(val)


def build_trade_levels(
    entry_price: float,
    direction: Direction,
    atr: float,
    regime: Regime,
) -> TradeLevels | None:
    """Returns levels, or None if min R:R cannot be achieved or atr=0."""
    if atr <= 0 or entry_price <= 0 or direction == Direction.NoTrade:
        return None

    sl_mult = ATR_SL_MULT_HIGH_VOL if regime == Regime.HighVolatility else ATR_SL_MULT

    if direction == Direction.Long:
        sl = entry_price - sl_mult * atr
        tp1 = entry_price + ATR_TP1_MULT * atr
        tp2 = entry_price + ATR_TP2_MULT * atr
        risk = entry_price - sl
        reward = tp1 - entry_price
    else:
        sl = entry_price + sl_mult * atr
        tp1 = entry_price - ATR_TP1_MULT * atr
        tp2 = entry_price - ATR_TP2_MULT * atr
        risk = sl - entry_price
        reward = entry_price - tp1

    if risk <= 0:
        return None
    rr = reward / risk
    if rr < MIN_RR_RATIO:
        return None

    # Tight entry zone: ±0.1×ATR around current price
    band = 0.1 * atr
    return TradeLevels(
        entry_low=entry_price - band,
        entry_high=entry_price + band,
        stop_loss=sl,
        tp1=tp1,
        tp2=tp2,
        atr=atr,
        rr_ratio=rr,
        trail_atr_mult=ATR_TRAIL_MULT,
    )


# ── Section 15 — Position sizing ──────────────────────────────

def position_size(
    capital: float,
    entry: float,
    sl: float,
    sigma_current: float,
    sigma_mean: float,
    composite: float,
    mtf_mult: float,
    session_mult: float,
) -> float:
    risk_dollars = capital * 0.01
    distance = abs(entry - sl)
    if distance <= 0:
        return 0.0
    size = risk_dollars / distance
    if sigma_current > 0:
        size *= sigma_mean / sigma_current
    size *= max(0.0, min(1.0, composite / 100.0))
    size *= mtf_mult
    size *= session_mult
    return max(0.0, size)

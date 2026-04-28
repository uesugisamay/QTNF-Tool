"""
QTNF Tool — Core dataclasses and enums.
Mirrors all output fields required by Section 00B.
"""

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional


class Regime(str, Enum):
    Trending = "TRENDING"
    Breakout = "BREAKOUT"
    HighVolatility = "HIGH_VOLATILITY"
    Sideways = "SIDEWAYS"


class Session(str, Enum):
    Asian = "ASIAN"
    London = "LONDON"
    NyLondonCross = "NY_LONDON_CROSS"
    NewYork = "NEW_YORK"
    OffHours = "OFF_HOURS"


class MtfResult(str, Enum):
    Confirmed = "CONFIRMED"
    Weak = "WEAK"
    Failed = "FAILED"


class MtfAlignment(str, Enum):
    Aligned = "ALIGNED"
    Opposed = "OPPOSED"
    Neutral = "NEUTRAL"


class Direction(str, Enum):
    Long = "LONG"
    Short = "SHORT"
    NoTrade = "NO_TRADE"


class Decision(str, Enum):
    StrongLong = "STRONG_LONG"
    Long = "LONG"
    StrongShort = "STRONG_SHORT"
    Short = "SHORT"
    NoTrade = "NO_TRADE"


class RoRStatus(str, Enum):
    Safe = "SAFE"
    Warning = "WARNING"
    Critical = "CRITICAL"


class SignalType(str, Enum):
    TrendLong = "TREND_LONG"
    TrendShort = "TREND_SHORT"
    SqueezeLong = "SQUEEZE_LONG"
    SqueezeShort = "SQUEEZE_SHORT"
    Nothing = "NONE"


@dataclass
class Candle:
    open_time: int  # ms timestamp
    open: float
    high: float
    low: float
    close: float
    volume: float


# ── Sub-score detail blocks (Section 00B requires these) ──────

@dataclass
class CorrelationDetail:
    rho: float = 0.0
    rho_instant: float = 0.0
    rho_lag1: float = 0.0
    lag: int = 0  # 0 or 1
    stability: float = 0.0
    z_score: float = 0.0
    rho_mean: float = 0.0
    rho_std: float = 0.0


@dataclass
class RegimeDetail:
    regime: Regime = Regime.Sideways
    confirmed_candles: int = 0
    sigma: float = 0.0
    sigma_mean: float = 0.0
    trend: float = 0.0
    volume_ratio: float = 0.0


@dataclass
class DerivativesDetailExt:
    funding_rate: float = 0.0
    oi_change: float = 0.0
    long_short_ratio: float = 1.0
    liq_spike: float = 0.0


@dataclass
class MomentumDetail:
    price: float = 0.0
    vwap: float = 0.0
    above_vwap: bool = False
    rsi: float = 50.0
    macd_line: float = 0.0
    macd_signal_line: float = 0.0
    macd_bullish: bool = False
    higher_highs: bool = False
    lower_lows: bool = False


@dataclass
class MtfDetail:
    primary_direction: Direction = Direction.NoTrade
    primary_score: float = 0.0
    confirm_15m: MtfAlignment = MtfAlignment.Neutral
    context_1h: MtfAlignment = MtfAlignment.Neutral
    result: MtfResult = MtfResult.Weak
    adjustment: float = 0.0


# ── Score & data containers ──────────────────────────────────

@dataclass
class ScoreBreakdown:
    correlation: float = 0.0
    regime: float = 0.0
    derivatives: float = 0.0
    momentum: float = 0.0
    mtf_adjustment: float = 0.0
    composite: float = 0.0


@dataclass
class DerivativesData:
    funding_rate: float = 0.0
    oi_change: float = 0.0   # % change vs previous
    long_short_ratio: float = 1.0
    liq_spike: float = 0.0


@dataclass
class TradeLevels:
    entry_low: float
    entry_high: float
    stop_loss: float
    tp1: float
    tp2: float
    atr: float
    rr_ratio: float
    trail_atr_mult: float = 1.5


@dataclass
class RiskOfRuin:
    win_rate: float = 0.45
    avg_win_r: float = 1.5
    avg_loss_r: float = 1.0
    risk_per_trade: float = 0.01
    ror_pct: float = 15.2
    edge: float = 0.125
    status: RoRStatus = RoRStatus.Warning
    note: str = "Default RoR — using conservative defaults until 50 trades logged"


@dataclass
class CoinSignal:
    coin: str
    score: ScoreBreakdown
    direction: Direction
    decision: Decision
    mtf: MtfResult
    flags: list[str] = field(default_factory=list)
    signal_type: SignalType = SignalType.Nothing
    trade_levels: Optional[TradeLevels] = None
    rank: int = 0
    confirmed_candles: int = 0  # signal_confirmed_for
    entry_allowed: bool = False
    correlation_detail: CorrelationDetail = field(default_factory=CorrelationDetail)
    regime_detail: RegimeDetail = field(default_factory=RegimeDetail)
    derivatives_detail: DerivativesDetailExt = field(default_factory=DerivativesDetailExt)
    momentum_detail: MomentumDetail = field(default_factory=MomentumDetail)
    mtf_detail: MtfDetail = field(default_factory=MtfDetail)
    reason: str = ""
    # ── Live ticker overlay (refreshed every few seconds) ────────
    last_price: float = 0.0
    price_change_24h_pct: float = 0.0
    price_source: str = ""  # "binance" | "bybit" | "okx" | "coingecko" | "coincap"


@dataclass
class ScanResult:
    timestamp_utc: str
    timeframe: str
    btc_event: bool
    btc_direction: Optional[str]
    btc_magnitude: Optional[float]
    btc_return_pct: float
    btc_theta: float
    regime: Regime
    regime_candles: int
    session: Session
    coins: list[CoinSignal]
    top_pick: Optional[CoinSignal]
    daily_loss_pct: float
    open_positions: int
    ror: RiskOfRuin
    circuit_breaker: bool
    circuit_breaker_reason: str = ""
    pipeline_stopped_reason: str = ""
    last_update_ms: int = 0
    feed_status: dict = field(default_factory=dict)  # {klines: "okx", funding: "okx", ws: "binance", ticker: "coingecko"}

    def to_dict(self) -> dict:
        return asdict(self)

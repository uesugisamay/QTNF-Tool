"""
QTNF Tool — Core dataclasses and enums.
"""

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional


class Regime(str, Enum):
    Trending = "Trending"
    Breakout = "Breakout"
    HighVolatility = "HighVolatility"
    Sideways = "Sideways"


class Session(str, Enum):
    Asian = "Asian"
    London = "London"
    NyLondonCross = "NyLondonCross"
    NewYork = "NewYork"
    OffHours = "OffHours"


class MtfResult(str, Enum):
    Confirmed = "Confirmed"
    Weak = "Weak"
    Failed = "Failed"


class Direction(str, Enum):
    Long = "Long"
    Short = "Short"
    NoTrade = "NoTrade"


@dataclass
class Candle:
    open_time: int  # ms timestamp
    open: float
    high: float
    low: float
    close: float
    volume: float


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
    oi_change: float = 0.0  # % change vs previous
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


@dataclass
class CoinSignal:
    coin: str
    score: ScoreBreakdown
    direction: Direction
    mtf: MtfResult
    flags: list[str] = field(default_factory=list)
    trade_levels: Optional[TradeLevels] = None
    rank: int = 0


@dataclass
class ScanResult:
    timestamp_utc: str
    timeframe: str
    btc_event: bool
    btc_direction: Optional[str]
    btc_magnitude: Optional[float]
    regime: Regime
    regime_candles: int
    session: Session
    coins: list[CoinSignal]
    top_pick: Optional[CoinSignal]
    daily_loss_pct: float
    open_positions: int
    ror_pct: float
    circuit_breaker: bool

    def to_dict(self) -> dict:
        return asdict(self)

// QTNF Tool — TypeScript types mirroring backend dataclasses.
// Enum string values match backend qtnf_types.py exactly (UPPERCASE).

export type Regime = "TRENDING" | "BREAKOUT" | "HIGH_VOLATILITY" | "SIDEWAYS";

export type Session =
  | "ASIAN"
  | "LONDON"
  | "NY_LONDON_CROSS"
  | "NEW_YORK"
  | "OFF_HOURS";

export type MtfResult = "CONFIRMED" | "WEAK" | "FAILED";

export type Direction = "LONG" | "SHORT" | "NO_TRADE";

export type Decision =
  | "STRONG_LONG"
  | "STRONG_SHORT"
  | "LONG"
  | "SHORT"
  | "NO_TRADE";

export type SignalType =
  | "TREND_LONG"
  | "TREND_SHORT"
  | "SQUEEZE_LONG"
  | "SQUEEZE_SHORT"
  | "NONE";

export type RoRStatus = "SAFE" | "WARNING" | "CRITICAL";

export interface ScoreBreakdown {
  correlation: number;
  regime: number;
  derivatives: number;
  momentum: number;
  mtf_adjustment: number;
  composite: number;
}

export interface CorrelationDetail {
  rho: number;
  stability: number;
  lag: number;
  is_breakdown: boolean;
}

export interface RegimeDetail {
  adx: number;
  bb_width: number;
  z_volume: number;
  conviction_pct: number;
}

export interface DerivativesDetailExt {
  funding_rate: number;
  oi_change: number;
  long_short_ratio: number;
  liq_spike: number;
  funding_score: number;
  oi_score: number;
  ls_score: number;
  liq_score: number;
}

export interface MomentumDetail {
  rsi: number;
  macd_hist: number;
  vwap_diff_pct: number;
  obv_slope: number;
}

export interface MtfDetail {
  primary_score: number;
  tf_15m_dir: Direction;
  tf_1h_dir: Direction;
  agreement_count: number;
}

export interface TradeLevels {
  entry_low: number;
  entry_high: number;
  stop_loss: number;
  tp1: number;
  tp2: number;
  atr: number;
  rr_ratio: number;
  trail_atr_mult: number;
}

export interface CoinSignal {
  coin: string;
  rank: number;
  score: ScoreBreakdown;
  direction: Direction;
  decision: Decision;
  mtf: MtfResult;
  signal_type: SignalType;
  flags: string[];
  trade_levels: TradeLevels | null;
  confirmed_candles: number;
  entry_allowed: boolean;
  correlation_detail: CorrelationDetail | null;
  regime_detail: RegimeDetail | null;
  derivatives_detail: DerivativesDetailExt | null;
  momentum_detail: MomentumDetail | null;
  mtf_detail: MtfDetail | null;
  reason: string;
  last_price: number;
  price_change_24h_pct: number;
  price_source: string;
}

export interface RiskOfRuin {
  win_rate: number;
  avg_win_r: number;
  avg_loss_r: number;
  risk_per_trade: number;
  ror_pct: number;
  edge: number;
  status: RoRStatus;
  note: string;
}

export interface ScanResult {
  timestamp_utc: string;
  timeframe: string;
  btc_event: boolean;
  btc_direction: string | null;
  btc_magnitude: number | null;
  btc_return_pct: number;
  btc_theta: number;
  regime: Regime;
  regime_candles: number;
  session: Session;
  coins: CoinSignal[];
  top_pick: CoinSignal | null;
  daily_loss_pct: number;
  open_positions: number;
  ror: RiskOfRuin;
  circuit_breaker: boolean;
  circuit_breaker_reason: string;
  pipeline_stopped_reason: string;
  last_update_ms: number;
  feed_status: Record<string, string>;
}

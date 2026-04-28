// QTNF Tool — shared types mirrored from backend dataclasses

export type Regime =
  | "Trending"
  | "Breakout"
  | "HighVolatility"
  | "Sideways";

export type Session =
  | "Asian"
  | "London"
  | "NyLondonCross"
  | "NewYork"
  | "OffHours";

export type MtfResult = "Confirmed" | "Weak" | "Failed";

export type Direction = "Long" | "Short" | "NoTrade";

export interface ScoreBreakdown {
  correlation: number;
  regime: number;
  derivatives: number;
  momentum: number;
  mtf_adjustment: number;
  composite: number;
}

export interface TradeLevels {
  entry_low: number;
  entry_high: number;
  stop_loss: number;
  tp1: number;
  tp2: number;
  atr: number;
  rr_ratio: number;
}

export interface CoinSignal {
  coin: string;
  score: ScoreBreakdown;
  direction: Direction;
  mtf: MtfResult;
  flags: string[];
  trade_levels: TradeLevels | null;
  rank: number;
}

export interface ScanResult {
  timestamp_utc: string;
  timeframe: string;
  btc_event: boolean;
  btc_direction: string | null;
  btc_magnitude: number | null;
  regime: Regime;
  regime_candles: number;
  session: Session;
  coins: CoinSignal[];
  top_pick: CoinSignal | null;
  daily_loss_pct: number;
  open_positions: number;
  ror_pct: number;
  circuit_breaker: boolean;
}

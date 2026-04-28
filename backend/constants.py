"""
QTNF Tool — Constants
Watchlist, timeframes, thresholds, weights.
"""

# ── Section 02: Watchlist ─────────────────────────────────────
WATCHLIST = [
    "ETH", "XRP", "DOGE", "BNB", "SOL",
    "WBT", "ADA", "BCH", "LINK", "AVAX",
    "LTC", "OKB", "TON",
]

NO_FUTURES_DATA = {"WBT", "OKB"}
WIDE_SPREAD_COINS = {"TON", "LTC"}

SYMBOLS = [f"{c}USDT" for c in WATCHLIST]

TIMEFRAMES = ["5m", "15m", "1h"]
CANDLE_LIMIT = 200

# ── Section 03: BTC Event θ (per timeframe) ──────────────────
THETA_BY_TF = {
    "1m": 0.001,   # 0.10%
    "5m": 0.003,   # 0.30%
    "15m": 0.005,  # 0.50%
    "1h": 0.008,   # 0.80%
    "4h": 0.015,   # 1.50%
}
DEFAULT_TF = "5m"
DEFAULT_THETA = THETA_BY_TF[DEFAULT_TF]

# ── Section 11: Composite weights ────────────────────────────
WEIGHT_CORRELATION = 0.35
WEIGHT_REGIME = 0.30
WEIGHT_DERIVATIVES = 0.25
WEIGHT_MOMENTUM = 0.10

# Sanity check (must sum to 1.0)
assert abs(
    WEIGHT_CORRELATION + WEIGHT_REGIME + WEIGHT_DERIVATIVES + WEIGHT_MOMENTUM - 1.0
) < 1e-9, "Composite weights must sum to 1.0"

# ── Section 04/05: Correlation ───────────────────────────────
CORRELATION_WINDOW = 50          # rolling Pearson over last 50 candles
RHO_HISTORY_FOR_STABILITY = 10   # last 10 ρ values for stability std
RHO_HISTORY_FOR_BREAKDOWN = 20   # last 20 ρ values for z-score
LOW_CORRELATION_THRESHOLD = 0.4  # below = LOW_CORRELATION flag
BREAKDOWN_Z_SCORE = -2.0
LOW_STABILITY_THRESHOLD = 0.6

# ── Section 06: Regime ───────────────────────────────────────
SIGMA_WINDOW = 20            # candles for σ
SIGMA_MEAN_WINDOWS = 5       # σ per 20-candle window, mean over last 5 windows
REGIME_TREND_LOOKBACK = 50
VOLUME_AVG_WINDOW = 20
HIGH_VOL_MULT = 2.0
BREAKOUT_VOL_MULT = 2.0
BREAKOUT_TREND_MIN = 0.001
BREAKOUT_SIGMA_MULT = 1.2
TRENDING_TREND_MIN = 0.001
TRENDING_SIGMA_MULT = 1.5
REGIME_CONFIRM_CANDLES = 3

# ── Section 07: Sessions (UTC hours) ─────────────────────────
SESSION_BOUNDARIES = {
    "ASIAN":           (0, 8),    # 00:00–07:59
    "LONDON":          (8, 13),   # 08:00–12:59
    "NY_LONDON_CROSS": (13, 14),  # 13:00–13:59 — no entries
    "NEW_YORK":        (14, 22),  # 14:00–21:59
    "OFF_HOURS":       (22, 24),  # 22:00–23:59 — no entries
}
SESSIONS_BLOCKED = {"NY_LONDON_CROSS", "OFF_HOURS"}
ASIAN_MIN_CORR_SCORE = 75
ASIAN_SIZE_MULT = 0.70

# ── Section 08: Derivatives thresholds ───────────────────────
LIQ_BUFFER_SIZE = 20
LIQ_SPIKE_PENALTY_THRESHOLD = 3.0

# ── Section 09: Momentum ─────────────────────────────────────
RSI_PERIOD = 14
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9
VWAP_WINDOW = 20
SWING_LOOKBACK = 100

# ── Section 11: Score thresholds ─────────────────────────────
SCORE_STRONG = 85
SCORE_VALID = 70
SIGNAL_CONFIRM_CANDLES = 2
BTC_EVENT_EXPIRY_CANDLES = 3

# ── Section 14: Risk of Ruin defaults ────────────────────────
ROR_DEFAULT_W = 0.45
ROR_DEFAULT_AVG_WIN_R = 1.5
ROR_DEFAULT_AVG_LOSS_R = 1.0
ROR_DEFAULT_RISK_PER_TRADE = 0.01
ROR_RUIN_THRESHOLD = 0.20
ROR_SAFE_LIMIT = 1.0
ROR_WARNING_LIMIT = 5.0
ROR_MIN_TRADES_FOR_REAL = 50

# ── Section 15: Risk Engine ──────────────────────────────────
RISK_PER_TRADE_PCT = 0.01           # 1% of capital
DAILY_LOSS_LIMIT_PCT = 3.0          # circuit breaker @ 3%
MAX_OPEN_TRADES = 4
ATR_PERIOD = 14
ATR_SL_MULT = 1.2
ATR_SL_MULT_HIGH_VOL = 1.8
ATR_TP1_MULT = 2.0
ATR_TP2_MULT = 3.5
ATR_TRAIL_MULT = 1.5
MIN_RR_RATIO = 1.5

# QTNF Tool — Real-Time Crypto Signal System

## Overview

Institute-grade BTC-driven altcoin signal scanner for 13 perpetual futures coins
(ETH, XRP, DOGE, BNB, SOL, WBT, ADA, BCH, LINK, AVAX, LTC, OKB, TON).
The Python FastAPI backend ingests public exchange REST + WebSocket streams,
runs an 8-gate signal pipeline on every 5m BTC candle close, and pushes
ScanResult snapshots to React clients via WebSocket.

Spec: see `attached_assets/Pasted--QTNF-TOOL-COMPLETE-REPLIT-SPECIFICATION-Full-Stack-Rea_1777366426320.txt`.

## Folder Structure (per spec — at repo root, NOT artifacts)

```
qtnf-tool/
├── backend/                    Python FastAPI
│   ├── requirements.txt
│   ├── main.py                 FastAPI app, /scan REST, /ws WebSocket hub, Enum-aware JSON
│   ├── pipeline.py             8-gate orchestrator (BTC event → ρ → regime → derivs → mom → MTF → score → risk)
│   ├── btc_engine.py           BTC return + θ_TF threshold detection
│   ├── correlation.py          Spearman ρ, lag, stability, breakdown flag
│   ├── regime.py               ADX/BB-width/Z-volume regime classifier
│   ├── derivatives.py          Funding / OI Δ / L-S ratio / liq-spike scoring
│   ├── momentum.py             RSI / MACD / VWAP-diff / OBV-slope
│   ├── mtf.py                  5m-primary + 15m/1h confluence (+5 / 0 / -10)
│   ├── score.py                Composite (0.35 ρ + 0.30 reg + 0.25 deriv + 0.10 mom) + MTF + thresholds
│   ├── risk.py                 ATR stops, TP1/TP2, trailing, RoR (fair-odds-equivalent W')
│   ├── false_signal_filter.py  Section 13 spike / spread / liquidation rejects
│   ├── session.py              UTC session classifier (Asian, London, NY-LDN cross, NY, OffHours)
│   ├── data_feed.py            Triple fallback feed: Binance → Bybit → OKX (+ WS subscriptions)
│   ├── state.py                CoinState w/ ρ-history, regime-history, signal-confirmation tracking
│   ├── qtnf_types.py           All dataclasses + str-Enum subclasses (renamed from `types.py`)
│   └── constants.py            13-coin watchlist, θ_TF map, weights, RoR defaults
└── frontend/                   React 18 + TS + Vite 5
    ├── package.json
    └── src/
        ├── App.tsx
        ├── components/
        │   ├── RegimeBar.tsx          BTC event/dir, regime badge, session, RoR pill, halt-reason banner
        │   ├── ScanSummary.tsx        Per-coin grid: Decision badge, score, confirmed candles, signal type
        │   ├── SignalDetail.tsx       Right-pane detail wrapper
        │   ├── ScoreBreakdown.tsx     Weighted contributions table
        │   ├── SubScoreDetails.tsx    Correlation / Regime / Derivatives / Momentum / MTF panels
        │   └── RiskPanel.tsx          Entry/SL/TP1/TP2/trail, RoR, false-signal flags
        ├── hooks/useWebSocket.ts
        ├── store/signalStore.ts       Zustand store, latest ScanResult + selected coin
        └── types.ts                   ScanResult mirror of backend qtnf_types (UPPERCASE enums)
```

## Stack

- **Backend**: Python 3.11, FastAPI, uvicorn, websockets, httpx, numpy, pandas, scipy, ta
- **Frontend**: React 18 + TypeScript + Vite 5, Zustand, Tailwind, lucide-react
- **Data source**: Public futures REST + WebSocket — no API keys
  - Primary: Binance · Fallback 1: Bybit · Fallback 2: OKX
  - In this region Binance & Bybit return HTTP 451/403, so OKX serves OHLCV (39/42 series; WBT not on OKX)
  - WebSocket stream connects to Binance (56 streams: 5m+15m+1h klines + forceOrder for 14 symbols)

## Workflows

- `Backend` → `cd backend && python main.py` (FastAPI on :8000 → externalPort 80, console)
- `Frontend` → `cd frontend && PORT=5000 BACKEND_PORT=8000 npm run dev` (Vite on :5000, webview)
- Vite proxies `/ws`, `/health`, `/scan` to backend:8000 (used when accessing Vite directly).
- The pnpm template's leftover stub artifacts (`api-server`, `mockup-sandbox`) were removed in Apr 2026 — QTNF lives at the repo root, not under `artifacts/`.

## Service routing (front door = Backend on externalPort 80)

The Replit dev URL `https://<id>.janeway.replit.dev/` (port 80 implicit) routes
to localPort 8000 = Backend. So FastAPI is the single entry point:

- `/health`, `/scan`, `/ws` → handled by FastAPI directly
- everything else (`/`, `/src/*`, `/@vite/*`, `/vite.svg`, …) → reverse-proxied
  by FastAPI to Vite at `http://127.0.0.1:5000`

This avoids the `:5000` in the URL, which mobile networks often block (DNS
"server IP not found"). Vite HMR is disabled (`server.hmr=false`) since the
proxy doesn't forward HMR's WebSocket upgrade — reload the page manually after
frontend changes.

## Pipeline gates (in order)

1. BTC event — |r_BTC| ≥ θ_TF (5m θ = 0.30%)
2. Correlation — ρ ≥ 0.55, stability ≥ 0.7, lag ≤ 2, no breakdown
3. Regime — TRENDING (ADX ≥ 25, expanding BB, z-vol ≥ 1)
4. Derivatives — funding/OI/L-S/liq composite ≥ 60
5. Momentum — RSI / MACD / VWAP / OBV alignment with BTC direction
6. MTF — 15m + 1h confluence
7. Score — composite ≥ 70 (valid), ≥ 85 (strong)
8. Risk + false-signal filter — RoR status, ATR stops, spread/liq/spike rejects

Pipeline halts at any failed gate; halt reason is surfaced in the top bar.
Session filter blocks entries during NY-LDN cross (13–14 UTC) and OffHours (22–24 UTC).

## RoR note

Spec's literal RoR formula assumes symmetric bets; with default 1.5R win / 1R loss it
returns 100% CRITICAL even at break-even. We use the standard fair-odds-equivalent
adjustment (W' = W / (1 + b·(W − 1))) so the published "size×0.5 until 50 trades"
intent matches a WARNING band (~1.66% with the spec defaults).

## Status

- ✅ Backend boots, loads OKX historical klines, connects Binance WS (56 streams)
- ✅ All 8 calc modules implemented + integrated through `pipeline.py`
- ✅ /scan returns full ScanResult with rich sub-detail dataclasses
- ✅ Frontend renders top bar, scan grid, score breakdown, sub-score detail panels, risk panel
- ✅ WebSocket hub broadcasts each scan to all connected clients
- ⚠️ Geo-blocked: Binance/Bybit REST 451/403 in this region — OKX fallback in use, WBT has no OKX OHLCV

## Live mode (Apr 2026)

UI shows continuous live data — not just on BTC events.

- `data_feed.poll_live_prices` polls Binance→Bybit→OKX→CoinGecko→CoinCap every ~4s and stores `live_prices`, 24h change, source in `AppState`.
- `pipeline._scan_with_observation` builds an "observation" ScanResult with all 13 coins (decision=NO_TRADE, flag `OBSERVATION`) whenever no BTC event/gate fires — so the table is always populated.
- `main.py` runs a `periodic_scan` task every 5s that mirrors `data_feed.get_active_sources()` into `state.feed_status` then calls `state.trigger_pipeline()` — broadcasts to WS clients.
- `ScanResult` carries `last_update_ms` + `feed_status`; each `CoinSignal` carries `last_price`, `price_change_24h_pct`, `price_source`.
- Frontend: `ScanSummary` has Price + 24h columns; `RegimeBar` shows "ws/ticker" sources, "upd Ns ago" age, and a slate "Live observation" banner (vs amber "Pipeline halted") when in observation mode.

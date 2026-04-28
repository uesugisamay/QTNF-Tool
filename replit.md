# QTNF Tool — Real-Time Crypto Signal System

## Overview

Full-stack real-time crypto signal scanner for 13 perpetual futures coins on Binance.
Backend ingests Binance public REST + WebSocket streams, runs a multi-module scoring
pipeline on every 5m candle close, and pushes results to React clients via WebSocket.

Spec: see `attached_assets/Pasted--QTNF-TOOL-COMPLETE-REPLIT-SPECIFICATION-Full-Stack-Rea_1777366426320.txt`.

## Folder Structure (per spec)

```
qtnf-tool/
├── backend/                  ← Python (FastAPI)
│   ├── requirements.txt
│   ├── main.py               ← FastAPI server, WebSocket hub
│   ├── btc_engine.py         ← BTC event detection [TODO core logic]
│   ├── correlation.py        ← Pearson correlation, lag, stability [TODO]
│   ├── regime.py             ← Regime classification [TODO]
│   ├── derivatives.py        ← Funding, OI, L/S ratio scoring [TODO]
│   ├── momentum.py           ← VWAP, RSI, MACD, swing structure [TODO]
│   ├── mtf.py                ← Multi-timeframe confluence [TODO]
│   ├── score.py              ← Composite score engine [TODO]
│   ├── risk.py               ← ATR stops, position sizing [TODO]
│   ├── session.py            ← Session filter (UTC hour-based) ✅
│   ├── data_feed.py          ← Binance REST + WebSocket fetcher ✅
│   ├── state.py              ← Shared app state (threading.Lock) ✅
│   ├── pipeline.py           ← Pipeline orchestrator (glue) ✅
│   ├── qtnf_types.py         ← All dataclasses/enums ✅
│   └── constants.py          ← Watchlist, thresholds ✅
└── frontend/                 ← React + TypeScript + Vite
    ├── package.json
    └── src/
        ├── App.tsx
        ├── components/
        │   ├── ScanSummary.tsx
        │   ├── SignalDetail.tsx
        │   ├── ScoreBreakdown.tsx
        │   ├── PriceChart.tsx
        │   ├── RiskPanel.tsx
        │   ├── RegimeBar.tsx
        │   └── TradeJournal.tsx
        ├── hooks/useWebSocket.ts
        └── store/signalStore.ts
```

> Note: `types.py` was renamed to `qtnf_types.py` to avoid shadowing Python's built-in `types` stdlib module.

## Stack

- **Backend**: Python 3.11, FastAPI 0.111, uvicorn, websockets, httpx, numpy, pandas, ta, scipy
- **Frontend**: React 18 + TypeScript + Vite 5, Zustand, lightweight-charts, recharts, Tailwind, lucide-react
- **Data source**: Binance Public Futures API (REST + WebSocket combined stream) — no auth keys

## Workflows

- `Backend` → `cd backend && python main.py` (port 8000, console)
- `Frontend` → `cd frontend && PORT=5000 BACKEND_PORT=8000 npm run dev` (port 5000, webview)

Vite dev server proxies `/ws` and `/health` to the backend.

## Status

- ✅ Backend boots, loads historical klines (where reachable), connects Binance WebSocket combined stream (28 streams).
- ✅ Frontend connects to `/ws`, displays regime bar, scan summary, signal detail panels.
- ⏳ Core scoring/calculation modules are placeholders — to be filled from the next user message.
- ⚠️ Some Binance REST endpoints may return HTTP 451 from this server region (Binance geo-restriction). WebSocket streams work normally.

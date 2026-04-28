import { useEffect, useState } from "react";
import { Activity, Clock, Zap, AlertTriangle, Radio } from "lucide-react";
import { useSignalStore } from "../store/signalStore";

const regimeColors: Record<string, string> = {
  TRENDING: "text-emerald-400 bg-emerald-500/10 border-emerald-500/30",
  BREAKOUT: "text-amber-400 bg-amber-500/10 border-amber-500/30",
  HIGH_VOLATILITY: "text-red-400 bg-red-500/10 border-red-500/30",
  SIDEWAYS: "text-slate-400 bg-slate-500/10 border-slate-500/30",
};

const sessionLabel: Record<string, string> = {
  ASIAN: "Asian",
  LONDON: "London",
  NY_LONDON_CROSS: "NY/LDN Cross",
  NEW_YORK: "New York",
  OFF_HOURS: "Off-Hours",
};

const rorColor: Record<string, string> = {
  SAFE: "text-long",
  WARNING: "text-amber-400",
  CRITICAL: "text-short",
};

function useTickingClock() {
  const [, set] = useState(0);
  useEffect(() => {
    const id = setInterval(() => set((n) => n + 1), 1000);
    return () => clearInterval(id);
  }, []);
}

function ageLabel(ts: number): string {
  if (!ts) return "—";
  const sec = Math.max(0, Math.floor((Date.now() - ts) / 1000));
  if (sec < 60) return `${sec}s ago`;
  const m = Math.floor(sec / 60);
  if (m < 60) return `${m}m ago`;
  const h = Math.floor(m / 60);
  return `${h}h ago`;
}

export function RegimeBar() {
  const scan = useSignalStore((s) => s.scan);
  const connected = useSignalStore((s) => s.connected);
  useTickingClock();

  if (!scan) {
    return (
      <div className="border-b border-border bg-panel px-4 py-2 text-xs text-muted">
        {connected ? "Waiting for first scan…" : "Connecting…"}
      </div>
    );
  }

  const isObservation = (scan.pipeline_stopped_reason || "").startsWith(
    "OBSERVATION",
  );
  const isHalted = !!scan.pipeline_stopped_reason && !isObservation;
  const tickerSrc = scan.feed_status?.ticker ?? "—";
  const wsSrc = scan.feed_status?.ws ?? "—";

  const regimeClass =
    regimeColors[scan.regime] ?? "text-slate-400 bg-slate-500/10";

  return (
    <div className="border-b border-border bg-panel">
      <div className="flex flex-wrap items-center gap-3 px-4 py-2 text-xs">
        <div className="flex items-center gap-1.5">
          <span
            className={`h-2 w-2 rounded-full ${
              connected ? "bg-emerald-400 animate-pulse" : "bg-red-400"
            }`}
          />
          <span className="text-muted">{connected ? "LIVE" : "OFFLINE"}</span>
        </div>

        <div className={`rounded border px-2 py-0.5 font-mono ${regimeClass}`}>
          {scan.regime} · {scan.regime_candles}c
        </div>

        <div className="flex items-center gap-1 text-muted">
          <Clock className="h-3 w-3" />
          <span>{sessionLabel[scan.session] ?? scan.session}</span>
        </div>

        <div
          className={`flex items-center gap-1 rounded border px-2 py-0.5 ${
            scan.btc_event
              ? "border-accent/40 bg-accent/10 text-accent"
              : "border-border bg-bg/50 text-muted"
          }`}
        >
          <Zap className="h-3 w-3" />
          <span className="font-mono">
            BTC{" "}
            {scan.btc_event ? (
              <>
                {scan.btc_direction} ·{" "}
                {(scan.btc_return_pct).toFixed(3)}% · θ
                {(scan.btc_theta * 100).toFixed(2)}%
              </>
            ) : (
              <>idle ({(scan.btc_return_pct).toFixed(3)}% / θ
                {(scan.btc_theta * 100).toFixed(2)}%)</>
            )}
          </span>
        </div>

        <div className="ml-auto flex items-center gap-3 text-muted">
          <div className="flex items-center gap-1">
            <Radio className="h-3 w-3" />
            <span className="font-mono text-[10px]">
              ws:{wsSrc} · ticker:{tickerSrc}
            </span>
          </div>
          <span className="font-mono text-[10px]">
            upd {ageLabel(scan.last_update_ms)}
          </span>
          <div className="flex items-center gap-1">
            <Activity className="h-3 w-3" />
            <span className={rorColor[scan.ror.status] ?? "text-muted"}>
              RoR {scan.ror.ror_pct.toFixed(2)}% · {scan.ror.status}
            </span>
          </div>
          <span>Open: {scan.open_positions}</span>
          <span
            className={
              scan.daily_loss_pct < -2 ? "text-short" : "text-muted"
            }
          >
            PnL {scan.daily_loss_pct.toFixed(2)}%
          </span>
          {scan.circuit_breaker && (
            <span className="rounded bg-short/20 px-2 py-0.5 text-short">
              CIRCUIT BREAKER
            </span>
          )}
        </div>
      </div>

      {isObservation && (
        <div className="flex items-center gap-2 border-t border-border bg-slate-500/5 px-4 py-1.5 text-xs text-slate-300">
          <Radio className="h-3 w-3" />
          <span>Live observation — showing real-time prices &amp; scores. {scan.pipeline_stopped_reason}</span>
        </div>
      )}
      {isHalted && (
        <div className="flex items-center gap-2 border-t border-border bg-amber-500/5 px-4 py-1.5 text-xs text-amber-300">
          <AlertTriangle className="h-3 w-3" />
          <span>Pipeline halted: {scan.pipeline_stopped_reason}</span>
        </div>
      )}
    </div>
  );
}

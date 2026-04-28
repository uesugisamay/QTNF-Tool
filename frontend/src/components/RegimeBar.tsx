import { Activity, Clock, Zap } from "lucide-react";
import { useSignalStore } from "../store/signalStore";

const regimeColors: Record<string, string> = {
  Trending: "text-emerald-400 bg-emerald-500/10 border-emerald-500/30",
  Breakout: "text-amber-400 bg-amber-500/10 border-amber-500/30",
  HighVolatility: "text-red-400 bg-red-500/10 border-red-500/30",
  Sideways: "text-slate-400 bg-slate-500/10 border-slate-500/30",
};

export function RegimeBar() {
  const scan = useSignalStore((s) => s.scan);
  const connected = useSignalStore((s) => s.connected);

  if (!scan) {
    return (
      <div className="border-b border-border bg-panel px-4 py-2 text-xs text-muted">
        {connected ? "Waiting for first scan…" : "Connecting…"}
      </div>
    );
  }

  const regimeClass =
    regimeColors[scan.regime] ?? "text-slate-400 bg-slate-500/10";

  return (
    <div className="flex items-center gap-4 border-b border-border bg-panel px-4 py-2 text-xs">
      <div className="flex items-center gap-1.5">
        <span
          className={`h-2 w-2 rounded-full ${
            connected ? "bg-emerald-400" : "bg-red-400"
          }`}
        />
        <span className="text-muted">{connected ? "LIVE" : "OFFLINE"}</span>
      </div>

      <div className={`rounded border px-2 py-0.5 font-mono ${regimeClass}`}>
        {scan.regime} · {scan.regime_candles}c
      </div>

      <div className="flex items-center gap-1 text-muted">
        <Clock className="h-3 w-3" />
        <span>{scan.session}</span>
      </div>

      {scan.btc_event && (
        <div className="flex items-center gap-1 rounded border border-accent/40 bg-accent/10 px-2 py-0.5 text-accent">
          <Zap className="h-3 w-3" />
          <span className="font-mono">
            BTC EVENT · {scan.btc_direction} ·{" "}
            {scan.btc_magnitude?.toFixed(2)}%
          </span>
        </div>
      )}

      <div className="ml-auto flex items-center gap-3 text-muted">
        <div className="flex items-center gap-1">
          <Activity className="h-3 w-3" />
          <span>RoR {scan.ror_pct.toFixed(1)}%</span>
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
  );
}

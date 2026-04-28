import { useSignalStore } from "../store/signalStore";

function Stat({
  label,
  value,
  highlight,
}: {
  label: string;
  value: string;
  highlight?: "long" | "short" | "muted";
}) {
  const color =
    highlight === "long"
      ? "text-long"
      : highlight === "short"
        ? "text-short"
        : "text-slate-200";
  return (
    <div>
      <div className="text-xs uppercase tracking-wide text-muted">{label}</div>
      <div className={`mt-0.5 font-mono text-sm ${color}`}>{value}</div>
    </div>
  );
}

export function RiskPanel() {
  const selected = useSignalStore((s) => s.getSelected());

  if (!selected) return null;

  const lvl = selected.trade_levels;

  if (!lvl) {
    return (
      <div className="rounded border border-border bg-panel p-4 text-sm text-muted">
        No trade levels — direction is {selected.direction}.
      </div>
    );
  }

  const isLong = selected.direction === "Long";

  return (
    <div className="rounded border border-border bg-panel p-4">
      <div className="mb-3 flex items-baseline justify-between">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-muted">
          Risk &amp; Levels
        </h3>
        <div className={isLong ? "text-long" : "text-short"}>
          {selected.direction.toUpperCase()}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <Stat
          label="Entry Range"
          value={`${lvl.entry_low.toFixed(4)} – ${lvl.entry_high.toFixed(4)}`}
        />
        <Stat
          label="Stop Loss"
          value={lvl.stop_loss.toFixed(4)}
          highlight="short"
        />
        <Stat label="TP1" value={lvl.tp1.toFixed(4)} highlight="long" />
        <Stat label="TP2" value={lvl.tp2.toFixed(4)} highlight="long" />
        <Stat label="ATR" value={lvl.atr.toFixed(4)} />
        <Stat label="R:R" value={lvl.rr_ratio.toFixed(2)} />
      </div>
    </div>
  );
}

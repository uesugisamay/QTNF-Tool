import { useSignalStore } from "../store/signalStore";

function Row({ label, value }: { label: string; value: number }) {
  const pct = Math.max(0, Math.min(100, value));
  const color =
    pct >= 75 ? "bg-long" : pct >= 50 ? "bg-amber-400" : "bg-slate-500";
  return (
    <div>
      <div className="mb-1 flex justify-between text-xs">
        <span className="text-muted">{label}</span>
        <span className="font-mono">{pct.toFixed(1)}</span>
      </div>
      <div className="h-2 w-full rounded-full bg-slate-700">
        <div
          className={`h-full rounded-full ${color}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

export function ScoreBreakdown() {
  const selected = useSignalStore((s) => s.getSelected());

  if (!selected) {
    return (
      <div className="rounded border border-border bg-panel p-4 text-sm text-muted">
        Select a coin to inspect its score.
      </div>
    );
  }

  const sb = selected.score;

  return (
    <div className="rounded border border-border bg-panel p-4">
      <div className="mb-3 flex items-baseline justify-between">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-muted">
          Score Breakdown
        </h3>
        <div className="font-mono text-2xl">
          {sb.composite.toFixed(1)}
          <span className="ml-1 text-xs text-muted">/ 100</span>
        </div>
      </div>
      <div className="space-y-3">
        <Row label="Correlation" value={sb.correlation} />
        <Row label="Regime" value={sb.regime} />
        <Row label="Derivatives" value={sb.derivatives} />
        <Row label="Momentum" value={sb.momentum} />
        <Row label="MTF Adjustment" value={sb.mtf_adjustment} />
      </div>
    </div>
  );
}

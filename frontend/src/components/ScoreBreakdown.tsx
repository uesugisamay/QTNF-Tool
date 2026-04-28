import { useSignalStore } from "../store/signalStore";

function Row({
  label,
  value,
  weight,
}: {
  label: string;
  value: number;
  weight?: string;
}) {
  const pct = Math.max(0, Math.min(100, value));
  const color =
    pct >= 75 ? "bg-long" : pct >= 50 ? "bg-amber-400" : "bg-slate-500";
  return (
    <div>
      <div className="mb-1 flex justify-between text-xs">
        <span className="text-muted">
          {label}
          {weight && <span className="ml-1 text-[10px] text-slate-500">{weight}</span>}
        </span>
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
  const compositeColor =
    sb.composite >= 85
      ? "text-long"
      : sb.composite >= 70
        ? "text-emerald-400"
        : sb.composite >= 50
          ? "text-amber-400"
          : "text-slate-400";

  return (
    <div className="rounded border border-border bg-panel p-4">
      <div className="mb-3 flex items-baseline justify-between">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-muted">
          {selected.coin} · Composite Score
        </h3>
        <div className={`font-mono text-2xl ${compositeColor}`}>
          {sb.composite.toFixed(1)}
          <span className="ml-1 text-xs text-muted">/ 100</span>
        </div>
      </div>
      <div className="space-y-3">
        <Row label="Correlation" value={sb.correlation} weight="× 0.35" />
        <Row label="Regime" value={sb.regime} weight="× 0.30" />
        <Row label="Derivatives" value={sb.derivatives} weight="× 0.25" />
        <Row label="Momentum" value={sb.momentum} weight="× 0.10" />
        <div>
          <div className="mb-1 flex justify-between text-xs">
            <span className="text-muted">MTF Adjustment</span>
            <span
              className={`font-mono ${
                sb.mtf_adjustment > 0
                  ? "text-long"
                  : sb.mtf_adjustment < 0
                    ? "text-short"
                    : "text-muted"
              }`}
            >
              {sb.mtf_adjustment > 0 ? "+" : ""}
              {sb.mtf_adjustment.toFixed(1)}
            </span>
          </div>
        </div>
      </div>

      <div className="mt-3 border-t border-border pt-3 text-xs leading-relaxed text-muted">
        {selected.reason}
      </div>
    </div>
  );
}

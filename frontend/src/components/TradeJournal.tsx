/**
 * Trade Journal — placeholder; backend trade history endpoint
 * will be wired in once trade-logging logic is provided.
 */
export function TradeJournal() {
  return (
    <div className="rounded border border-border bg-panel p-4">
      <h3 className="mb-2 text-sm font-semibold uppercase tracking-wide text-muted">
        Trade Journal
      </h3>
      <p className="text-xs text-muted">
        No trades logged yet. Recent trades will appear here.
      </p>
    </div>
  );
}

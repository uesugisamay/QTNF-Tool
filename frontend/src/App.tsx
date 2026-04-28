import { RegimeBar } from "./components/RegimeBar";
import { ScanSummary } from "./components/ScanSummary";
import { SignalDetail } from "./components/SignalDetail";
import { useWebSocket } from "./hooks/useWebSocket";

export default function App() {
  useWebSocket();

  return (
    <div className="flex h-screen flex-col bg-bg text-slate-200">
      <header className="flex items-center justify-between border-b border-border bg-panel px-4 py-2">
        <div className="flex items-baseline gap-3">
          <h1 className="text-lg font-bold tracking-tight">QTNF Tool</h1>
          <span className="text-xs text-muted">
            Real-Time Crypto Signal System · Binance Public API
          </span>
        </div>
      </header>

      <RegimeBar />

      <main className="grid flex-1 grid-cols-1 overflow-hidden md:grid-cols-[420px_1fr]">
        <aside className="border-r border-border overflow-hidden">
          <ScanSummary />
        </aside>
        <section className="overflow-hidden">
          <SignalDetail />
        </section>
      </main>
    </div>
  );
}

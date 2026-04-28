import { create } from "zustand";
import type { CoinSignal, ScanResult } from "../types";

interface SignalState {
  scan: ScanResult | null;
  selectedCoin: string | null;
  connected: boolean;
  setScan: (s: ScanResult) => void;
  selectCoin: (coin: string | null) => void;
  setConnected: (c: boolean) => void;
  getSelected: () => CoinSignal | null;
}

export const useSignalStore = create<SignalState>((set, get) => ({
  scan: null,
  selectedCoin: null,
  connected: false,

  setScan: (s) =>
    set((state) => ({
      scan: s,
      selectedCoin: state.selectedCoin ?? s.top_pick?.coin ?? null,
    })),

  selectCoin: (coin) => set({ selectedCoin: coin }),

  setConnected: (c) => set({ connected: c }),

  getSelected: () => {
    const { scan, selectedCoin } = get();
    if (!scan || !selectedCoin) return null;
    return scan.coins.find((c) => c.coin === selectedCoin) ?? null;
  },
}));

import {
  Activity,
  AlertTriangle,
  BatteryCharging,
  Bot,
  RefreshCw,
  SlidersHorizontal,
  TrendingUp,
  Zap,
} from "lucide-react";
import { api } from "../api";
import type { TabId } from "../utils/format";

interface HeaderProps {
  tab: TabId;
  onTabChange: (tab: TabId) => void;
  anomalyCount: number;
  syncing: boolean;
  onSync: () => void;
}

export function Header({ tab, onTabChange, anomalyCount, syncing, onSync }: HeaderProps) {
  const tabs: ReadonlyArray<readonly [TabId, string, typeof Activity]> = [
    ["arena", "Prognose", Activity],
    ["trading", "Trading Desk", BatteryCharging],
    ["stocks", "Aktien", TrendingUp],
    ["agent", "KI-Agent", Bot],
    ["anomalies", `Anomalien (${anomalyCount})`, AlertTriangle],
    ["csv", "Betrieb", SlidersHorizontal],
  ];

  return (
    <header className="sticky top-0 z-20 bg-[#050912]/85 backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-6 py-3">
        <div className="flex items-center gap-3">
          <div className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-amber-400/20 via-emerald-500/20 to-sky-500/20 ring-1 ring-amber-400/35">
            <Zap className="bolt-glow-amber h-4 w-4 fill-amber-300 text-amber-300" />
          </div>
          <div className="flex flex-col">
            <div className="flex items-center gap-2">
              <h1 className="bg-gradient-to-r from-white via-emerald-100 to-amber-200 bg-clip-text text-sm font-extrabold tracking-tight text-transparent">
                GridPulse Arena
              </h1>
              <span
                title="Live-Daten der Bundesnetzagentur (SMARD)"
                className="hidden items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-semibold text-emerald-300 sm:inline-flex"
              >
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" />
                SMARD Live
              </span>
              <span
                title="Europäische Netzfrequenz (Nennwert 50 Hz)"
                className="hidden items-center gap-1 rounded-full border border-amber-400/25 bg-amber-400/10 px-2 py-0.5 font-mono text-[10px] font-semibold text-amber-300 xl:inline-flex"
              >
                <Zap className="h-2.5 w-2.5 fill-amber-300 text-amber-300" />
                50.00 Hz
              </span>
            </div>
            <span className="hidden text-[10px] text-slate-500 sm:block">
              DE-Stromnetz · KI-Prognose · Speicher-Trading
            </span>
          </div>
        </div>

        <nav
          role="tablist"
          aria-label="Hauptnavigation"
          className="order-3 flex w-full gap-1 overflow-x-auto pb-0.5 lg:order-2 lg:w-auto lg:pb-0"
        >
          {tabs.map(([id, label, Icon]) => (
            <button
              key={id}
              role="tab"
              aria-selected={tab === id}
              onClick={() => onTabChange(id)}
              className={`inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                tab === id
                  ? "bg-gradient-to-r from-emerald-500/20 to-amber-500/10 text-emerald-200 ring-1 ring-emerald-400/45 shadow-[0_0_16px_rgba(16,185,129,0.18)]"
                  : "text-slate-400 hover:bg-slate-900/90 hover:text-slate-100"
              }`}
            >
              <Icon className={`h-3.5 w-3.5 ${tab === id ? "text-amber-300" : ""}`} />
              {label}
            </button>
          ))}
        </nav>

        <div className="order-2 flex items-center gap-1.5 lg:order-3">
          <a
            href={`${api.baseUrl}/metrics`}
            target="_blank"
            rel="noreferrer"
            className="rounded-lg border border-slate-800 bg-slate-900/90 px-2.5 py-1.5 text-[11px] font-medium text-slate-400 hover:border-amber-400/35 hover:text-amber-200"
          >
            /metrics
          </a>
          <a
            href={`${api.baseUrl}/docs`}
            target="_blank"
            rel="noreferrer"
            className="rounded-lg border border-slate-800 bg-slate-900/90 px-2.5 py-1.5 text-[11px] font-medium text-slate-400 hover:border-sky-400/35 hover:text-sky-200"
          >
            API
          </a>
          <button
            onClick={onSync}
            disabled={syncing}
            className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-emerald-600 to-teal-500 px-3 py-1.5 text-xs font-semibold text-white shadow-[0_0_14px_rgba(16,185,129,0.28)] transition hover:brightness-110 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} />
            Sync
          </button>
        </div>
      </div>
      <div className="energy-rail" />
    </header>
  );
}

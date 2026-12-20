import {
  Activity,
  AlertTriangle,
  BatteryCharging,
  Bot,
  RefreshCw,
  TrendingUp,
  Upload,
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
    ["arena", "Prognose & 24h-Ausblick", Activity],
    ["trading", "Trading Desk (BESS)", BatteryCharging],
    ["stocks", "Aktien-Impact", TrendingUp],
    ["agent", "KI-Agent", Bot],
    ["anomalies", `Anomalien (${anomalyCount})`, AlertTriangle],
    ["csv", "Betrieb & CSV", Upload],
  ];

  return (
    <header className="sticky top-0 z-20 border-b border-slate-800/80 bg-[#070b14]/90 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-6 py-3.5">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/30">
            <Zap className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-base font-bold tracking-tight text-white">GridPulse Arena</h1>
            <p className="text-[11px] text-slate-400">Stromnetz-Prognose · HiGHS LP Trading · KI-Agent</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <a
            href={`${api.baseUrl}/metrics`}
            target="_blank"
            rel="noreferrer"
            className="rounded-lg border border-slate-800 bg-slate-900 px-2.5 py-1.5 text-[11px] font-medium text-slate-400 hover:border-slate-700 hover:text-slate-200"
          >
            /metrics
          </a>
          <a
            href={`${api.baseUrl}/docs`}
            target="_blank"
            rel="noreferrer"
            className="rounded-lg border border-slate-800 bg-slate-900 px-2.5 py-1.5 text-[11px] font-medium text-slate-400 hover:border-slate-700 hover:text-slate-200"
          >
            API Docs
          </a>
          <button
            onClick={onSync}
            disabled={syncing}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} />
            {syncing ? "Sync..." : "Live-Sync"}
          </button>
        </div>
      </div>

      <nav className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-6 pb-2.5">
        {tabs.map(([id, label, Icon]) => (
          <button
            key={id}
            onClick={() => onTabChange(id)}
            className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-1.5 text-xs font-medium transition ${
              tab === id
                ? "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/40"
                : "text-slate-400 hover:bg-slate-900 hover:text-slate-200"
            }`}
          >
            <Icon className="h-3.5 w-3.5" />
            {label}
          </button>
        ))}
      </nav>
    </header>
  );
}

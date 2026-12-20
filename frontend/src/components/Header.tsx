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
    <header className="sticky top-0 z-20 border-b border-slate-800/70 bg-[#070b14]/85 backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-6 py-3">
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/30">
            <Zap className="h-4 w-4" />
          </div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-sm font-bold tracking-tight text-white">GridPulse Arena</h1>
            <span className="hidden items-center gap-1.5 rounded-full border border-emerald-500/25 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-medium text-emerald-300 sm:inline-flex">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" />
              SMARD Live
            </span>
          </div>
        </div>

        <nav className="order-3 flex w-full gap-1 overflow-x-auto pb-0.5 lg:order-2 lg:w-auto lg:pb-0">
          {tabs.map(([id, label, Icon]) => (
            <button
              key={id}
              onClick={() => onTabChange(id)}
              className={`inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                tab === id
                  ? "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/35"
                  : "text-slate-400 hover:bg-slate-900 hover:text-slate-100"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </button>
          ))}
        </nav>

        <div className="order-2 flex items-center gap-1.5 lg:order-3">
          <a
            href={`${api.baseUrl}/metrics`}
            target="_blank"
            rel="noreferrer"
            className="rounded-lg border border-slate-800 bg-slate-900/90 px-2.5 py-1.5 text-[11px] font-medium text-slate-400 hover:border-slate-700 hover:text-slate-200"
          >
            /metrics
          </a>
          <a
            href={`${api.baseUrl}/docs`}
            target="_blank"
            rel="noreferrer"
            className="rounded-lg border border-slate-800 bg-slate-900/90 px-2.5 py-1.5 text-[11px] font-medium text-slate-400 hover:border-slate-700 hover:text-slate-200"
          >
            API
          </a>
          <button
            onClick={onSync}
            disabled={syncing}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} />
            {syncing ? "Sync" : "Sync"}
          </button>
        </div>
      </div>
    </header>
  );
}

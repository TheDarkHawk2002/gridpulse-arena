import { Activity, Sparkles, TrendingUp, Zap } from "lucide-react";
import type { HealthResponse, KeyPredictions, ModelScorecard, StockImpactResponse } from "../api";
import { fmtTime } from "../utils/format";

interface HeroKpisProps {
  kp: KeyPredictions | null | undefined;
  topScore: ModelScorecard | undefined;
  health: HealthResponse | null;
  stockImpact: StockImpactResponse | null;
}

export function HeroKpis({ kp, topScore, health, stockImpact }: HeroKpisProps) {
  return (
    <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <div className="relative overflow-hidden rounded-2xl border border-emerald-500/30 bg-gradient-to-br from-emerald-950/40 via-slate-900 to-slate-900 p-5">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-emerald-400">
          <span>24h Peak-Prognose</span>
          <Sparkles className="h-4 w-4" />
        </div>
        <div className="mt-2 flex items-baseline gap-2">
          <span className="text-3xl font-bold tracking-tight text-white">
            {kp ? `${kp.next_peak_gw.toFixed(1)} GW` : "–"}
          </span>
          <span className="text-xs text-slate-400">{kp ? fmtTime(kp.next_peak_ts_utc) : ""}</span>
        </div>
        <div className="mt-2 flex items-center justify-between text-xs">
          <span className="text-slate-400">Tief: {kp ? `${kp.next_low_gw.toFixed(1)} GW` : "–"}</span>
          {kp && (
            <span
              className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                kp.grid_status === "Preisspitzen-Risiko"
                  ? "bg-amber-500/20 text-amber-300"
                  : kp.grid_status === "Erhoehte Last"
                    ? "bg-sky-500/20 text-sky-300"
                    : "bg-emerald-500/20 text-emerald-300"
              }`}
            >
              {kp.grid_status}
            </span>
          )}
        </div>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>Bestes Modell</span>
          <Activity className="h-4 w-4 text-purple-400" />
        </div>
        <div className="mt-2 flex items-baseline gap-2">
          <span className="text-3xl font-bold tracking-tight text-white">
            {topScore ? `${topScore.mape_pct} %` : "–"}
          </span>
          <span className="text-xs text-emerald-400">Fehler (MAPE)</span>
        </div>
        <div className="mt-2 flex items-center justify-between text-xs">
          <span className="truncate text-slate-300">{topScore ? topScore.label : "–"}</span>
          <span className="ml-2 shrink-0 font-mono text-purple-300">
            {topScore ? `R² ${topScore.r2_score}` : ""}
          </span>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>Strompreis &amp; Grünstrom</span>
          <Zap className="h-4 w-4 text-amber-400" />
        </div>
        <div className="mt-2 flex items-baseline gap-2">
          <span className="text-3xl font-bold tracking-tight text-white">
            {kp?.latest_price_eur_mwh != null ? `${kp.latest_price_eur_mwh.toFixed(0)} €` : "–"}
          </span>
          <span className="text-xs text-slate-400">/ MWh</span>
        </div>
        <div className="mt-2 flex items-center justify-between text-xs text-slate-400">
          <span>Erneuerbare: {kp?.latest_renewables_pct != null ? `${kp.latest_renewables_pct} %` : "–"}</span>
          <span>{health ? `${health.energy_rows} Std. DB` : ""}</span>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>Aktien-Backtest</span>
          <TrendingUp className="h-4 w-4 text-indigo-400" />
        </div>
        <div className="mt-2 flex items-baseline gap-2">
          <span className="text-3xl font-bold tracking-tight text-white">
            {stockImpact?.backtest_hit_rate_pct != null ? `${stockImpact.backtest_hit_rate_pct} %` : "–"}
          </span>
          <span className="text-xs text-slate-400">Trefferquote</span>
        </div>
        <div className="mt-2 flex items-center justify-between text-xs">
          <span className="text-slate-400">5 DE-Aktien</span>
          <span className="rounded-full bg-slate-800 px-2 py-0.5 text-[10px] text-slate-300">
            Rauschen dominiert
          </span>
        </div>
      </div>
    </section>
  );
}

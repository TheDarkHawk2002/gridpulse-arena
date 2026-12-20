import { Activity, BatteryCharging, Sparkles, Zap } from "lucide-react";
import type { BessSimulationResponse, HealthResponse, KeyPredictions, ModelScorecard } from "../api";
import { fmtTime } from "../utils/format";

interface HeroKpisProps {
  kp: KeyPredictions | null | undefined;
  scorecards: ModelScorecard[] | undefined;
  health: HealthResponse | null;
  bess: BessSimulationResponse | null;
  onJumpToTrading: () => void;
}

export function HeroKpis({ kp, scorecards, health, bess, onJumpToTrading }: HeroKpisProps) {
  const topScore = scorecards?.[0];
  const pytorchScore = scorecards?.find((s) => s.model_name === "ml_pytorch_mlp");
  const mlBess = bess?.scorecards?.[0];

  return (
    <section className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <div className="rounded-2xl border border-emerald-500/30 bg-gradient-to-br from-emerald-950/35 via-slate-900/90 to-slate-900/90 p-4">
        <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-emerald-400">
          <span>24h Peak</span>
          <Sparkles className="h-3.5 w-3.5" />
        </div>
        <div className="mt-1.5 flex items-baseline gap-2">
          <span className="text-2xl font-bold tracking-tight text-white tabular-nums sm:text-3xl">
            {kp ? `${kp.next_peak_gw.toFixed(1)} GW` : "–"}
          </span>
          <span className="text-[11px] text-slate-400">{kp ? fmtTime(kp.next_peak_ts_utc) : ""}</span>
        </div>
        <div className="mt-1.5 flex items-center justify-between text-[11px]">
          <span className="text-slate-400">Tief {kp ? `${kp.next_low_gw.toFixed(1)} GW` : "–"}</span>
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

      <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4">
        <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-slate-400">
          <span>Prognose-Fehler</span>
          <Activity className="h-3.5 w-3.5 text-purple-400" />
        </div>
        <div className="mt-1.5 flex items-baseline gap-2">
          <span className="text-2xl font-bold tracking-tight text-white tabular-nums sm:text-3xl">
            {topScore ? `${topScore.mape_pct} %` : "–"}
          </span>
          <span className="text-[11px] text-slate-400">SMARD</span>
        </div>
        <div className="mt-1.5 flex items-center justify-between text-[11px]">
          <span className="text-purple-300">PyTorch {pytorchScore ? `${pytorchScore.mape_pct} %` : "–"}</span>
          <span className="font-mono text-slate-400">{topScore ? `R² ${topScore.r2_score}` : ""}</span>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4">
        <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-slate-400">
          <span>EPEX Spot</span>
          <Zap className="h-3.5 w-3.5 text-amber-400" />
        </div>
        <div className="mt-1.5 flex items-baseline gap-1.5">
          <span className="text-2xl font-bold tracking-tight text-white tabular-nums sm:text-3xl">
            {kp?.latest_price_eur_mwh != null ? `${kp.latest_price_eur_mwh.toFixed(0)} €` : "–"}
          </span>
          <span className="text-[11px] text-slate-400">/MWh</span>
        </div>
        <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-400">
          <span className="text-emerald-300">
            {kp?.latest_renewables_pct != null ? `${kp.latest_renewables_pct} % Grün` : "–"}
          </span>
          <span className="font-mono">{health ? `${health.energy_rows}h` : ""}</span>
        </div>
      </div>

      <button
        type="button"
        onClick={onJumpToTrading}
        className="group rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 text-left transition hover:border-emerald-500/40 hover:bg-slate-900"
      >
        <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-slate-400 group-hover:text-emerald-300">
          <span>BESS LP ({bess?.days_simulated ?? 20}T)</span>
          <BatteryCharging className="h-3.5 w-3.5 text-emerald-400" />
        </div>
        <div className="mt-1.5 flex items-baseline gap-1.5">
          <span className="text-2xl font-bold tracking-tight text-emerald-300 tabular-nums sm:text-3xl">
            {mlBess ? `+${Math.round(mlBess.total_pnl_eur).toLocaleString("de-DE")} €` : "–"}
          </span>
        </div>
        <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-400">
          <span>Capture {mlBess ? `${mlBess.capture_rate_pct} %` : "–"}</span>
          <span className="font-mono text-sky-300">Sharpe {mlBess ? mlBess.sharpe_ratio : "–"}</span>
        </div>
      </button>
    </section>
  );
}

import { Activity, BatteryCharging, Flame, Zap } from "lucide-react";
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
  const smardScore = scorecards?.find((s) => s.model_name === "official_smard");
  const pytorchScore = scorecards?.find((s) => s.model_name === "ml_pytorch_mlp");
  const mlBess = bess?.scorecards?.[0];
  const topShort =
    topScore?.model_name === "ml_pytorch_mlp"
      ? "PyTorch #1"
      : topScore?.model_name === "ml_ensemble"
        ? "Ensemble #1"
        : "SMARD #1";

  return (
    <section className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {/* 24h Peak Load */}
      <div className="volt-panel relative overflow-hidden rounded-2xl border border-emerald-500/35 bg-gradient-to-br from-emerald-950/45 via-slate-900/90 to-slate-950/95 p-4">
        <Zap
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-3 -right-2 h-20 w-20 text-emerald-400/[0.06]"
        />
        <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-emerald-400">
          <span
            title="Prognostizierter Spitzenverbrauch im deutschen Stromnetz in den nächsten 24 Stunden"
            className="inline-flex cursor-help items-center gap-1"
          >
            <Zap className="bolt-glow-emerald h-3 w-3 fill-emerald-400 text-emerald-300" />
            24h Peak · DE-Last
          </span>
          <svg viewBox="0 0 36 12" className="h-3 w-9 text-emerald-400/70" fill="none">
            <path d="M1 6 Q 5 1, 9 6 T 17 6 T 25 6 T 33 6" stroke="currentColor" strokeWidth="1.6" />
          </svg>
        </div>
        <div className="mt-1.5 flex items-baseline gap-2">
          <span className="text-2xl font-extrabold tracking-tight text-white tabular-nums sm:text-3xl">
            {kp ? `${kp.next_peak_gw.toFixed(1)} GW` : "–"}
          </span>
          <span className="text-[11px] text-slate-400">{kp ? fmtTime(kp.next_peak_ts_utc) : ""}</span>
        </div>
        <div className="mt-1.5 flex items-center justify-between text-[11px]">
          <span className="text-slate-400">Tief {kp ? `${kp.next_low_gw.toFixed(1)} GW` : "–"}</span>
          {kp && (
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                kp.grid_status === "Preisspitzen-Risiko"
                  ? "bg-amber-400/20 text-amber-300 ring-1 ring-amber-400/30"
                  : kp.grid_status === "Erhoehte Last"
                    ? "bg-sky-500/20 text-sky-300"
                    : "bg-emerald-500/20 text-emerald-300"
              }`}
            >
              {kp.grid_status === "Preisspitzen-Risiko" && <Flame className="h-2.5 w-2.5" />}
              {kp.grid_status}
            </span>
          )}
        </div>
      </div>

      {/* Forecast Accuracy */}
      <div className="volt-panel relative overflow-hidden rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 transition hover:border-purple-400/35">
        <Activity
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-3 -right-2 h-20 w-20 text-purple-400/[0.05]"
        />
        <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-slate-400">
          <span
            title="Durchschnittlicher prozentualer Fehler (MAPE) auf ungesehenen Teststunden – kleiner ist besser"
            className="cursor-help underline decoration-dotted decoration-slate-600 underline-offset-4"
          >
            Prognose-Fehler (MAPE)
          </span>
          <Activity className="h-3.5 w-3.5 text-purple-400" />
        </div>
        <div className="mt-1.5 flex items-baseline gap-2">
          <span className="text-2xl font-extrabold tracking-tight text-white tabular-nums sm:text-3xl">
            {topScore ? `${topScore.mape_pct} %` : "–"}
          </span>
          <span className="text-[11px] font-semibold text-emerald-300">{topShort}</span>
        </div>
        <div className="mt-1.5 flex items-center justify-between text-[11px]">
          <span className="text-purple-300">
            {topScore?.model_name === "official_smard"
              ? `PyTorch ${pytorchScore ? `${pytorchScore.mape_pct} %` : "–"}`
              : `SMARD ${smardScore ? `${smardScore.mape_pct} %` : "–"}`}
          </span>
          <span className="font-mono text-slate-400">{topScore ? `R² ${topScore.r2_score}` : ""}</span>
        </div>
      </div>

      {/* EPEX High-Voltage Spot Price */}
      <div className="volt-panel relative overflow-hidden rounded-2xl border border-amber-400/25 bg-gradient-to-br from-amber-950/20 via-slate-900/85 to-slate-950/90 p-4 transition hover:border-amber-400/45">
        <Zap
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-3 -right-2 h-20 w-20 fill-amber-400/[0.05] text-amber-400/[0.08]"
        />
        <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-amber-300/90">
          <span
            title="Aktueller Börsen-Strompreis Deutschland/Luxemburg (EPEX Day-Ahead)"
            className="cursor-help underline decoration-dotted decoration-amber-500/40 underline-offset-4"
          >
            Strompreis (EPEX)
          </span>
          <Zap className="bolt-glow-amber h-3.5 w-3.5 fill-amber-300 text-amber-300" />
        </div>
        <div className="mt-1.5 flex items-baseline gap-1.5">
          <span className="text-2xl font-extrabold tracking-tight text-amber-200 tabular-nums sm:text-3xl">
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

      {/* BESS LP Quick Jump */}
      <button
        type="button"
        onClick={onJumpToTrading}
        className="volt-panel group relative overflow-hidden rounded-2xl border border-sky-400/25 bg-gradient-to-br from-sky-950/25 via-slate-900/85 to-slate-950/90 p-4 text-left transition hover:border-emerald-400/50"
      >
        <BatteryCharging
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-3 -right-2 h-20 w-20 text-sky-400/[0.06]"
        />
        <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-sky-300 group-hover:text-emerald-300">
          <span title="Simulierter Netto-Gewinn eines 10-MW/20-MWh-Batteriespeichers via HiGHS Linear Program (Klick für Details)">
            Batteriespeicher ({bess?.days_simulated ?? 77}T)
          </span>
          <BatteryCharging className="bolt-glow-emerald h-4 w-4 text-emerald-400" />
        </div>
        <div className="mt-1.5 flex items-baseline gap-1.5">
          <span className="text-2xl font-extrabold tracking-tight text-emerald-300 tabular-nums sm:text-3xl">
            {mlBess ? `+${Math.round(mlBess.total_pnl_eur).toLocaleString("de-DE")} €` : "–"}
          </span>
        </div>
        <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-400">
          <span title="Hochgerechneter Jahresertrag pro Megawatt Speicherleistung">
            {mlBess ? `${mlBess.annualized_keur_per_mw} k€/MW/J` : "–"}
          </span>
          <span
            title="Anteil am theoretisch perfekten Arbitrage-Gewinn (100 % = perfekte Zukunftskenntnis)"
            className="font-mono text-sky-300"
          >
            Capture {mlBess ? `${mlBess.capture_rate_pct}%` : "–"}
          </span>
        </div>
      </button>
    </section>
  );
}

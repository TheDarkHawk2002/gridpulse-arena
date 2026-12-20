import { CloudSun, Cpu, Download } from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { BessSimulationResponse, WeatherAblationResponse } from "../api";
import { downloadFile, TOOLTIP_STYLE } from "../utils/format";

interface TradingDeskTabProps {
  bess: BessSimulationResponse;
  bessLoading?: boolean;
  weather: WeatherAblationResponse | null;
  bessCap: number;
  onBessCapChange: (cap: number) => void;
  bessFee: number;
  onBessFeeChange: (fee: number) => void;
  bessDeg: number;
  onBessDegChange: (deg: number) => void;
  bessCycles: number;
  onBessCyclesChange: (cyc: number) => void;
}

export function TradingDeskTab({
  bess,
  bessLoading = false,
  weather,
  bessCap,
  onBessCapChange,
  bessFee,
  onBessFeeChange,
  bessDeg,
  onBessDegChange,
  bessCycles,
  onBessCyclesChange,
}: TradingDeskTabProps) {
  const mlCard = bess.scorecards[0];
  const dispatchData = bess.latest_day_dispatch.map((pt) => ({
    hourLabel: `${String(pt.hour).padStart(2, "0")}:00`,
    price_eur_mwh: pt.price_eur_mwh,
    ml_signal_eur_mwh: pt.ml_signal_eur_mwh,
    discharge_mw: pt.ml_discharge_mw > 0 ? pt.ml_discharge_mw : 0,
    charge_neg_mw: pt.ml_charge_mw > 0 ? -pt.ml_charge_mw : 0,
    soc_pct: pt.ml_soc_pct,
  }));

  function handleExportDispatchCsv() {
    const header = "hour,ts_utc,epex_eur_mwh,ml_signal_eur_mwh,charge_mw,discharge_mw,soc_pct";
    const rows = bess.latest_day_dispatch.map(
      (p) => `${p.hour},${p.ts_utc},${p.price_eur_mwh},${p.ml_signal_eur_mwh},${p.ml_charge_mw},${p.ml_discharge_mw},${p.ml_soc_pct}`
    );
    downloadFile(`bess_dispatch_${bess.latest_day_date ?? "latest"}.csv`, [header, ...rows].join("\n"), "text/csv;charset=utf-8");
  }

  return (
    <div className={`space-y-5 transition-opacity ${bessLoading ? "opacity-65" : "opacity-100"}`}>
      {/* BESS KPI Row */}
      {mlCard && (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <div className="rounded-2xl border border-emerald-500/30 bg-emerald-950/20 p-4">
            <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-emerald-400">
              <span>Netto P&amp;L ({bess.days_simulated}T)</span>
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/20 px-1.5 py-0.5 text-[9px]">
                <Cpu className={`h-2.5 w-2.5 ${bessLoading ? "animate-spin" : ""}`} />
                {bessLoading ? "LP rechnet…" : "HiGHS LP"}
              </span>
            </div>
            <div className="mt-1.5 text-2xl font-bold text-white tabular-nums sm:text-3xl">
              {mlCard.total_pnl_eur.toLocaleString("de-DE")} €
            </div>
            <div className="mt-1 text-[11px] text-slate-400">
              {bess.power_mw} MW / {bess.capacity_mwh} MWh · {bess.efficiency_pct}% η
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4">
            <div
              title="Hochgerechneter Jahresertrag pro MW Speicherleistung & Anteil am theoretischen Optimum (Capture)"
              className="cursor-help text-[10px] font-semibold uppercase tracking-wider text-slate-400 underline decoration-dotted decoration-slate-600 underline-offset-4"
            >
              Ertrag / Capture
            </div>
            <div className="mt-1.5 flex items-baseline gap-2">
              <span className="text-2xl font-bold text-emerald-300 tabular-nums sm:text-3xl">
                {mlCard.annualized_keur_per_mw} k€
              </span>
              <span className="text-[11px] text-slate-400">/MW/J</span>
            </div>
            <div className="mt-1 text-[11px] text-slate-400">
              Capture {mlCard.capture_rate_pct}% · Win {mlCard.win_days_pct}%
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4">
            <div
              title="Annualisierte Cashflow-Sharpe & Sortino (365T EPEX, ohne Batterie-CAPEX; Sortino >20 wegen sehr weniger Verlusttage)"
              className="cursor-help text-[10px] font-semibold uppercase tracking-wider text-slate-400 underline decoration-dotted decoration-slate-600 underline-offset-4"
            >
              Cashflow-Sharpe / Sortino
            </div>
            <div className="mt-1.5 flex items-baseline gap-2">
              <span className="text-2xl font-bold text-white tabular-nums sm:text-3xl">{mlCard.sharpe_ratio}</span>
              <span className="font-mono text-xs text-sky-300">
                / {mlCard.sortino_ratio >= 20 ? ">20" : mlCard.sortino_ratio}
              </span>
            </div>
            <div className="mt-1 text-[11px] text-slate-400">
              {mlCard.cycles_used} Zyklen · Cap {bess.max_daily_cycles}/T
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4">
            <div
              title="Value at Risk (5 %-schlechtester Handelstag), Maximaler Rückgang (DD) & Conditional VaR"
              className="cursor-help text-[10px] font-semibold uppercase tracking-wider text-slate-400 underline decoration-dotted decoration-slate-600 underline-offset-4"
            >
              VaR 95% / Max DD
            </div>
            <div className="mt-1.5 text-2xl font-bold text-amber-300 tabular-nums sm:text-3xl">
              {mlCard.var_95_eur.toLocaleString("de-DE")} €
            </div>
            <div className="mt-1 text-[11px] text-slate-400">
              DD -{mlCard.max_drawdown_eur.toLocaleString("de-DE")} € · CVaR {mlCard.cvar_95_eur.toLocaleString("de-DE")} €
            </div>
          </div>
        </div>
      )}

      {/* P&L Bridge Strip + Parameter Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800/90 bg-slate-900/65 px-4 py-3">
        {mlCard && (
          <div className="flex flex-wrap items-center gap-2 font-mono text-xs">
            <span className="rounded-lg bg-slate-950 px-2.5 py-1 text-slate-300">
              Brutto <strong className="text-white">{mlCard.gross_pnl_eur.toLocaleString("de-DE")} €</strong>
            </span>
            <span className="text-slate-600">−</span>
            <span className="rounded-lg bg-slate-950 px-2.5 py-1 text-indigo-300">
              Fee {mlCard.fee_cost_eur.toLocaleString("de-DE")} €
            </span>
            <span className="text-slate-600">−</span>
            <span className="rounded-lg bg-slate-950 px-2.5 py-1 text-amber-300">
              LFP {mlCard.degradation_cost_eur.toLocaleString("de-DE")} €
            </span>
            <span className="text-slate-600">=</span>
            <span className="rounded-lg bg-emerald-500/15 px-2.5 py-1 font-bold text-emerald-300">
              {mlCard.total_pnl_eur.toLocaleString("de-DE")} €
            </span>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-2 text-[11px]">
          <div className="flex items-center gap-1 rounded-lg bg-slate-950 p-1 ring-1 ring-slate-800">
            <span className="px-1 text-slate-500">MWh</span>
            {[10, 20, 40].map((c) => (
              <button
                key={c}
                onClick={() => onBessCapChange(c)}
                className={`rounded px-1.5 py-0.5 font-medium ${bessCap === c ? "bg-emerald-600 text-white" : "text-slate-400 hover:text-white"}`}
              >
                {c}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-1 rounded-lg bg-slate-950 p-1 ring-1 ring-slate-800">
            <span className="px-1 text-slate-500">Fee</span>
            {[0, 2, 5].map((f) => (
              <button
                key={f}
                onClick={() => onBessFeeChange(f)}
                className={`rounded px-1.5 py-0.5 font-medium ${bessFee === f ? "bg-indigo-600 text-white" : "text-slate-400 hover:text-white"}`}
              >
                {f}€
              </button>
            ))}
          </div>
          <div className="flex items-center gap-1 rounded-lg bg-slate-950 p-1 ring-1 ring-slate-800">
            <span className="px-1 text-slate-500">LFP</span>
            {[0, 8, 12].map((d) => (
              <button
                key={d}
                onClick={() => onBessDegChange(d)}
                className={`rounded px-1.5 py-0.5 font-medium ${bessDeg === d ? "bg-amber-600 text-white" : "text-slate-400 hover:text-white"}`}
              >
                {d}€
              </button>
            ))}
          </div>
          <div className="flex items-center gap-1 rounded-lg bg-slate-950 p-1 ring-1 ring-slate-800">
            <span className="px-1 text-slate-500">Zyk/T</span>
            {[1.0, 1.5, 2.0].map((cy) => (
              <button
                key={cy}
                onClick={() => onBessCyclesChange(cy)}
                className={`rounded px-1.5 py-0.5 font-medium ${bessCycles === cy ? "bg-purple-600 text-white" : "text-slate-400 hover:text-white"}`}
              >
                {cy.toFixed(1)}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Main Trading Charts: Cumulative P&L + 24h LP Dispatch & SoC */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Kumulierte P&amp;L (€) · Walk-Forward</h2>
            <span className="font-mono text-[10px] text-slate-500">SoC 10–90 %</span>
          </div>

          <div className="h-[290px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={bess.daily_pnl}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis dataKey="trade_date" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={16} />
                <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} unit=" €" width={60} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line type="monotone" dataKey="perfect_cum_eur" name="Optimum" stroke="#94a3b8" strokeWidth={1.6} strokeDasharray="5 4" dot={false} isAnimationActive={false} />
                <Line type="monotone" dataKey="ml_bot_cum_eur" name="ML + HiGHS LP" stroke="#10b981" strokeWidth={2.6} dot={false} isAnimationActive={false} />
                <Line type="monotone" dataKey="rule_bot_cum_eur" name="Regel-Bot" stroke="#f59e0b" strokeWidth={1.8} dot={false} isAnimationActive={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
          <div className="mb-3 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-semibold text-white">24h LP-Dispatch &amp; SoC (%)</h2>
              <span className="font-mono text-[11px] text-slate-400">{bess.latest_day_date ?? ""}</span>
            </div>
            <button
              onClick={handleExportDispatchCsv}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-[11px] font-medium text-slate-300 hover:border-emerald-500/50 hover:text-white"
            >
              <Download className="h-3 w-3" />
              CSV
            </button>
          </div>

          <div className="h-[190px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={dispatchData} syncId="bessDay">
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis dataKey="hourLabel" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={16} />
                <YAxis yAxisId="mw" tick={{ fill: "#38bdf8", fontSize: 10 }} domain={[-bess.power_mw, bess.power_mw]} unit=" MW" width={50} />
                <YAxis yAxisId="eur" orientation="right" tick={{ fill: "#f59e0b", fontSize: 10 }} unit=" €" width={44} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <ReferenceLine yAxisId="mw" y={0} stroke="#475569" />
                <Bar yAxisId="mw" dataKey="discharge_mw" name="Entladen (+MW)" fill="#10b981" radius={[3, 3, 0, 0]} isAnimationActive={false} />
                <Bar yAxisId="mw" dataKey="charge_neg_mw" name="Laden (-MW)" fill="#38bdf8" radius={[0, 0, 3, 3]} isAnimationActive={false} />
                <Line yAxisId="eur" type="monotone" dataKey="price_eur_mwh" name="EPEX Ist" stroke="#f59e0b" strokeWidth={2} dot={false} isAnimationActive={false} />
                <Line yAxisId="eur" type="monotone" dataKey="ml_signal_eur_mwh" name="ML-Signal" stroke="#94a3b8" strokeWidth={1.4} strokeDasharray="4 3" dot={false} isAnimationActive={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>

          <div className="mt-2 h-[90px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={dispatchData} syncId="bessDay">
                <defs>
                  <linearGradient id="socFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#c084fc" stopOpacity={0.35} />
                    <stop offset="100%" stopColor="#c084fc" stopOpacity={0.04} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis dataKey="hourLabel" tick={{ fill: "#64748b", fontSize: 9 }} minTickGap={16} />
                <YAxis domain={[0, 100]} ticks={[10, 50, 90]} tick={{ fill: "#c084fc", fontSize: 9 }} unit="%" width={50} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <ReferenceLine y={90} stroke="#a855f7" strokeDasharray="3 3" />
                <ReferenceLine y={10} stroke="#a855f7" strokeDasharray="3 3" />
                <Area type="monotone" dataKey="soc_pct" name="SoC (%)" stroke="#c084fc" strokeWidth={2} fill="url(#socFill)" isAnimationActive={false} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Scorecards + Weather Ablation */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
          <h3 className="mb-3 text-sm font-semibold text-white">Strategie-Vergleich</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-[10px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="py-2 pr-2">Strategie</th>
                  <th className="py-2 pr-2">P&amp;L</th>
                  <th className="py-2 pr-2">k€/MW/J</th>
                  <th className="py-2 pr-2">Capture</th>
                  <th className="py-2 pr-2">Sharpe</th>
                  <th className="py-2 pr-2">VaR 95%</th>
                  <th className="py-2">DD</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/50">
                {bess.scorecards.map((s) => (
                  <tr key={s.strategy_id}>
                    <td className="py-2 pr-2 font-medium text-white">{s.label}</td>
                    <td className="py-2 pr-2 font-mono text-emerald-300">{s.total_pnl_eur.toLocaleString("de-DE")} €</td>
                    <td className="py-2 pr-2 font-mono text-sky-300">{s.annualized_keur_per_mw}</td>
                    <td className="py-2 pr-2 font-mono text-slate-200">{s.capture_rate_pct}%</td>
                    <td className="py-2 pr-2 font-mono text-slate-200">{s.sharpe_ratio}</td>
                    <td className="py-2 pr-2 font-mono text-slate-300">{s.var_95_eur.toLocaleString("de-DE")} €</td>
                    <td className="py-2 font-mono text-amber-300">-{s.max_drawdown_eur.toLocaleString("de-DE")} €</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 border-t border-slate-800/70 pt-2.5 text-[11px] text-slate-500">
            <span className="font-semibold text-slate-400">Limitationen:</span> nur Day-Ahead (kein 15-Min-Intraday) · Price-Taker ohne Slippage · keine Anlageberatung
          </p>
        </div>

        {weather && (
          <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="inline-flex items-center gap-2 text-sm font-semibold text-white">
                <CloudSun className="h-4 w-4 text-sky-400" />
                Open-Meteo Wetter-Ablation
              </h3>
              <span className="rounded-full bg-sky-500/15 px-2 py-0.5 text-[10px] text-sky-300">{weather.weather_source}</span>
            </div>
            <div className="grid grid-cols-4 gap-2.5 text-xs">
              <div className="rounded-xl bg-slate-950 p-3">
                <div className="text-[10px] text-slate-500">Temp</div>
                <div className="mt-1 font-mono text-base font-bold text-white">{weather.latest_temp_c ?? "–"} °C</div>
              </div>
              <div className="rounded-xl bg-slate-950 p-3">
                <div className="text-[10px] text-slate-500">Wind 100m</div>
                <div className="mt-1 font-mono text-base font-bold text-white">
                  {weather.latest_wind_100m_kmh != null ? `${weather.latest_wind_100m_kmh} km/h` : "–"}
                </div>
              </div>
              <div className="rounded-xl bg-slate-950 p-3">
                <div className="text-[10px] text-slate-500">Solar</div>
                <div className="mt-1 font-mono text-base font-bold text-white">
                  {weather.latest_solar_rad_wm2 != null ? `${weather.latest_solar_rad_wm2} W/m²` : "–"}
                </div>
              </div>
              <div className="rounded-xl bg-slate-950 p-3">
                <div className="text-[10px] text-slate-500" title="Verbleibende Stromlast ohne Wind & Solar">
                  Restlast
                </div>
                <div className="mt-1 font-mono text-base font-bold text-amber-300">{weather.latest_residual_load_gw ?? "–"} GW</div>
              </div>
            </div>
            <div
              title="Live A/B-Test (HGB, 1 Wetter-Punkt): Vergleich des Lastprognose-Fehlers (MAE) ohne vs. mit Wetterdaten"
              className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-2 font-mono text-xs"
            >
              <span className="text-slate-400">Lastfehler ohne Wetter: {weather.mae_without_weather_gw} GW</span>
              <span className="text-emerald-400">mit Wetter: {weather.mae_with_weather_gw} GW</span>
              <span className="font-bold text-sky-300">
                {weather.improvement_pct >= 0 ? `+${weather.improvement_pct}%` : `${weather.improvement_pct}%`}
              </span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

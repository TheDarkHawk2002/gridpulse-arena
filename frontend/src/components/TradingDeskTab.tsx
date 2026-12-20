import { CloudSun, Cpu } from "lucide-react";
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
import { TOOLTIP_STYLE } from "../utils/format";

interface TradingDeskTabProps {
  bess: BessSimulationResponse;
  weather: WeatherAblationResponse | null;
  bessCap: number;
  onBessCapChange: (cap: number) => void;
  bessFee: number;
  onBessFeeChange: (fee: number) => void;
  bessDeg: number;
  onBessDegChange: (deg: number) => void;
}

export function TradingDeskTab({
  bess,
  weather,
  bessCap,
  onBessCapChange,
  bessFee,
  onBessFeeChange,
  bessDeg,
  onBessDegChange,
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

  return (
    <div className="space-y-6">
      {/* BESS Key Quant Metrics */}
      {mlCard && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-2xl border border-emerald-500/30 bg-emerald-950/20 p-5">
            <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-emerald-400">
              <span>ML + LP P&amp;L ({bess.days_simulated} Tage)</span>
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/20 px-2 py-0.5 text-[10px]">
                <Cpu className="h-3 w-3" /> HiGHS LP
              </span>
            </div>
            <div className="mt-2 text-3xl font-bold text-white">
              {mlCard.total_pnl_eur.toLocaleString("de-DE")} €
            </div>
            <div className="mt-1 text-xs text-slate-400">
              {bess.power_mw} MW / {bess.capacity_mwh} MWh · {bess.efficiency_pct}% η
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
            <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
              Capture Rate (vs. LP-Optimum)
            </div>
            <div className="mt-2 text-3xl font-bold text-emerald-300">{mlCard.capture_rate_pct} %</div>
            <div className="mt-1 text-xs text-slate-400">Gewinntage: {mlCard.win_days_pct} %</div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
            <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
              Sharpe Ratio (ann.)
            </div>
            <div className="mt-2 text-3xl font-bold text-white">{mlCard.sharpe_ratio}</div>
            <div className="mt-1 text-xs text-slate-400">
              Zyklen: {mlCard.cycles_used} · Cap {bess.max_daily_cycles}/Tag
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
            <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
              Risiko (VaR 95% / Max DD)
            </div>
            <div className="mt-2 text-3xl font-bold text-amber-300">
              {mlCard.var_95_eur.toLocaleString("de-DE")} €
            </div>
            <div className="mt-1 text-xs text-slate-400">
              Max DD: -{mlCard.max_drawdown_eur.toLocaleString("de-DE")} € · CVaR: {mlCard.cvar_95_eur.toLocaleString("de-DE")} €
            </div>
          </div>
        </div>
      )}

      {/* Parameter Controls + Cumulative Walk-Forward P&L */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-white">
                Batteriespeicher-Arbitrage: Kumulierte P&amp;L (€)
              </h2>
              <p className="text-xs text-slate-400">
                Expanding Walk-Forward · HiGHS LP · SoC 10–90 % · SoC-Neutralität
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <div className="flex items-center gap-1 rounded-lg bg-slate-950 p-1 ring-1 ring-slate-800">
                <span className="px-1 text-slate-400">MWh:</span>
                {[10, 20, 40].map((c) => (
                  <button
                    key={c}
                    onClick={() => onBessCapChange(c)}
                    className={`rounded px-1.5 py-0.5 font-medium ${
                      bessCap === c ? "bg-emerald-600 text-white" : "text-slate-400 hover:text-white"
                    }`}
                  >
                    {c}
                  </button>
                ))}
              </div>
              <div className="flex items-center gap-1 rounded-lg bg-slate-950 p-1 ring-1 ring-slate-800">
                <span className="px-1 text-slate-400">Fee:</span>
                {[0, 2, 5].map((f) => (
                  <button
                    key={f}
                    onClick={() => onBessFeeChange(f)}
                    className={`rounded px-1.5 py-0.5 font-medium ${
                      bessFee === f ? "bg-indigo-600 text-white" : "text-slate-400 hover:text-white"
                    }`}
                  >
                    {f}€
                  </button>
                ))}
              </div>
              <div className="flex items-center gap-1 rounded-lg bg-slate-950 p-1 ring-1 ring-slate-800">
                <span className="px-1 text-slate-400">LFP:</span>
                {[0, 8, 12].map((d) => (
                  <button
                    key={d}
                    onClick={() => onBessDegChange(d)}
                    className={`rounded px-1.5 py-0.5 font-medium ${
                      bessDeg === d ? "bg-amber-600 text-white" : "text-slate-400 hover:text-white"
                    }`}
                  >
                    {d}€
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="h-[290px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={bess.daily_pnl}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis dataKey="trade_date" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={16} />
                <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} unit=" €" width={62} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line
                  type="monotone"
                  dataKey="perfect_cum_eur"
                  name="Perfect Foresight (LP-Optimum)"
                  stroke="#94a3b8"
                  strokeWidth={1.6}
                  strokeDasharray="5 4"
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="ml_bot_cum_eur"
                  name="ML-Prognose + HiGHS LP (€)"
                  stroke="#10b981"
                  strokeWidth={2.6}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="rule_bot_cum_eur"
                  name="Fester Zeitplan-Bot (€)"
                  stroke="#f59e0b"
                  strokeWidth={1.8}
                  dot={false}
                  isAnimationActive={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 24h HiGHS LP Hourly Dispatch & Synchronized SoC Trajectory */}
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-white">
                24h HiGHS LP-Dispatch &amp; Ladezustand (SoC %)
              </h2>
              <p className="text-xs text-slate-400">
                Letzter Handelstag ({bess.latest_day_date ?? "–"}) · Blau = Laden (-MW) · Grün = Entladen (+MW)
              </p>
            </div>
            <span className="rounded-full bg-purple-500/15 px-2.5 py-0.5 text-[10px] font-medium text-purple-300">
              scipy HiGHS
            </span>
          </div>

          <div className="h-[190px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={dispatchData} syncId="bessDay">
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis dataKey="hourLabel" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={16} />
                <YAxis
                  yAxisId="mw"
                  tick={{ fill: "#38bdf8", fontSize: 10 }}
                  domain={[-bess.power_mw, bess.power_mw]}
                  unit=" MW"
                  width={52}
                />
                <YAxis
                  yAxisId="eur"
                  orientation="right"
                  tick={{ fill: "#f59e0b", fontSize: 10 }}
                  unit=" €"
                  width={46}
                />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <ReferenceLine yAxisId="mw" y={0} stroke="#475569" />
                <Bar
                  yAxisId="mw"
                  dataKey="discharge_mw"
                  name="Entladen (+MW)"
                  fill="#10b981"
                  radius={[3, 3, 0, 0]}
                  isAnimationActive={false}
                />
                <Bar
                  yAxisId="mw"
                  dataKey="charge_neg_mw"
                  name="Laden (-MW)"
                  fill="#38bdf8"
                  radius={[0, 0, 3, 3]}
                  isAnimationActive={false}
                />
                <Line
                  yAxisId="eur"
                  type="monotone"
                  dataKey="price_eur_mwh"
                  name="EPEX Ist (€/MWh)"
                  stroke="#f59e0b"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  yAxisId="eur"
                  type="monotone"
                  dataKey="ml_signal_eur_mwh"
                  name="ML-Signal (€/MWh)"
                  stroke="#94a3b8"
                  strokeWidth={1.4}
                  strokeDasharray="4 3"
                  dot={false}
                  isAnimationActive={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>

          <div className="mt-2 h-[92px] w-full">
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
                <YAxis domain={[0, 100]} ticks={[10, 50, 90]} tick={{ fill: "#c084fc", fontSize: 9 }} unit="%" width={52} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <ReferenceLine y={90} stroke="#a855f7" strokeDasharray="3 3" />
                <ReferenceLine y={10} stroke="#a855f7" strokeDasharray="3 3" />
                <Area
                  type="monotone"
                  dataKey="soc_pct"
                  name="Ladezustand SoC (%)"
                  stroke="#c084fc"
                  strokeWidth={2}
                  fill="url(#socFill)"
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Strategy Scorecards + Open-Meteo Weather Ablation */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="mb-3 text-sm font-semibold text-white">Strategie-Scorecards (identische LP-Physik)</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-[11px] text-slate-400">
                <tr>
                  <th className="py-2 pr-2">Strategie</th>
                  <th className="py-2 pr-2">P&amp;L (€)</th>
                  <th className="py-2 pr-2">Capture</th>
                  <th className="py-2 pr-2">Sharpe</th>
                  <th className="py-2 pr-2">VaR 95%</th>
                  <th className="py-2">Max DD</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {bess.scorecards.map((s) => (
                  <tr key={s.strategy_id}>
                    <td className="py-2.5 pr-2 font-medium text-white">{s.label}</td>
                    <td className="py-2.5 pr-2 font-mono text-emerald-300">
                      {s.total_pnl_eur.toLocaleString("de-DE")} €
                    </td>
                    <td className="py-2.5 pr-2 font-mono text-slate-200">{s.capture_rate_pct} %</td>
                    <td className="py-2.5 pr-2 font-mono text-slate-200">{s.sharpe_ratio}</td>
                    <td className="py-2.5 pr-2 font-mono text-slate-300">
                      {s.var_95_eur.toLocaleString("de-DE")} €
                    </td>
                    <td className="py-2.5 font-mono text-amber-300">
                      -{s.max_drawdown_eur.toLocaleString("de-DE")} €
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {weather && (
          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="inline-flex items-center gap-2 text-sm font-semibold text-white">
                <CloudSun className="h-4 w-4 text-sky-400" />
                Open-Meteo Wetter &amp; Residuallast (Ablation)
              </h3>
              <span className="rounded-full bg-sky-500/15 px-2 py-0.5 text-[10px] text-sky-300">
                {weather.weather_source}
              </span>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
              <div className="rounded-xl bg-slate-950 p-3">
                <div className="text-[10px] text-slate-500">Temp. DE</div>
                <div className="mt-1 font-mono text-base font-bold text-white">
                  {weather.latest_temp_c ?? "–"} °C
                </div>
              </div>
              <div className="rounded-xl bg-slate-950 p-3">
                <div className="text-[10px] text-slate-500">Wind 100m</div>
                <div className="mt-1 font-mono text-base font-bold text-white">
                  {weather.latest_wind_100m_kmh ?? "–"} km/h
                </div>
              </div>
              <div className="rounded-xl bg-slate-950 p-3">
                <div className="text-[10px] text-slate-500">Solar</div>
                <div className="mt-1 font-mono text-base font-bold text-white">
                  {weather.latest_solar_rad_wm2 ?? "–"} W/m²
                </div>
              </div>
              <div className="rounded-xl bg-slate-950 p-3">
                <div className="text-[10px] text-slate-500">Residuallast</div>
                <div className="mt-1 font-mono text-base font-bold text-amber-300">
                  {weather.latest_residual_load_gw ?? "–"} GW
                </div>
              </div>
            </div>
            <div className="mt-3 flex items-center justify-between rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-2.5 font-mono text-xs">
              <span className="text-slate-400">Ohne Wetter: {weather.mae_without_weather_gw} GW</span>
              <span className="text-emerald-400">Mit Wetter: {weather.mae_with_weather_gw} GW</span>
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

import { Flame, Sun, Wind, Zap } from "lucide-react";
import {
  Area,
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
import type { ArenaCompareResponse } from "../api";
import { fmtTime, toGw, TOOLTIP_STYLE } from "../utils/format";

interface ArenaTabProps {
  arena: ArenaCompareResponse;
  hours: number;
  onHoursChange: (hours: number) => void;
  showAllModels: boolean;
  onToggleAllModels: () => void;
}

function priceHeatColor(price: number, minP: number, maxP: number): string {
  const ratio = maxP > minP ? Math.max(0, Math.min(1, (price - minP) / (maxP - minP))) : 0.5;
  if (ratio < 0.35) {
    const a = 0.25 + (0.35 - ratio) * 1.4;
    return `rgba(16, 185, 129, ${a.toFixed(2)})`;
  }
  if (ratio < 0.7) {
    const a = 0.18 + (ratio - 0.35) * 1.2;
    return `rgba(245, 158, 11, ${a.toFixed(2)})`;
  }
  const a = 0.35 + (ratio - 0.7) * 1.8;
  return `rgba(244, 63, 94, ${a.toFixed(2)})`;
}

export function ArenaTab({
  arena,
  hours,
  onHoursChange,
  showAllModels,
  onToggleAllModels,
}: ArenaTabProps) {
  const histPoints = arena.points.map((p) => ({
    label: fmtTime(p.ts_utc),
    load_gw: toGw(p.load_mwh),
    official_gw: toGw(p.official_forecast_mwh),
    ensemble_gw: toGw(p.ml_ensemble_mwh),
    pytorch_gw: toGw(p.ml_pytorch_mwh),
    hgb_gw: toGw(p.ml_hgb_mwh),
    future_gw: null as number | null,
    band_range: null as [number, number] | null,
    price_eur_mwh: p.price_eur_mwh,
    renewable_share_pct: p.renewable_share_pct,
  }));

  const splitLabel = histPoints.length > 0 ? histPoints[histPoints.length - 1].label : undefined;

  const futurePoints = arena.future_24h.map((f) => ({
    label: fmtTime(f.ts_utc),
    load_gw: null as number | null,
    official_gw: null as number | null,
    ensemble_gw: null as number | null,
    pytorch_gw: null as number | null,
    hgb_gw: null as number | null,
    future_gw: toGw(f.predicted_mwh),
    band_range: [toGw(f.pred_low_mwh) ?? 0, toGw(f.pred_high_mwh) ?? 0] as [number, number],
    price_eur_mwh: null as number | null,
    renewable_share_pct: null as number | null,
  }));

  if (histPoints.length > 0 && futurePoints.length > 0) {
    histPoints[histPoints.length - 1].future_gw = histPoints[histPoints.length - 1].load_gw;
  }

  const combinedChart = [...histPoints, ...futurePoints];
  const maxMape = Math.max(1, ...arena.scorecards.map((s) => s.mape_pct));

  // Build 7x24 EPEX price heatmap matrix
  const heatLookup = new Map<string, { price: number; load: number }>();
  let minHeat = Infinity;
  let maxHeat = -Infinity;
  for (const c of arena.price_heatmap) {
    heatLookup.set(`${c.day_idx}-${c.hour}`, { price: c.avg_price_eur_mwh, load: c.avg_load_gw });
    if (c.avg_price_eur_mwh < minHeat) minHeat = c.avg_price_eur_mwh;
    if (c.avg_price_eur_mwh > maxHeat) maxHeat = c.avg_price_eur_mwh;
  }
  const days = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
  const mix = arena.energy_mix;
  const mixTotal = mix && mix.total_load_gw > 0 ? mix.total_load_gw : 1;

  return (
    <div className="space-y-5">
      {/* Main Forecast Chart */}
      <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <Zap className="bolt-glow-amber h-4 w-4 fill-amber-300 text-amber-300" />
            <h2 className="text-sm font-semibold text-white">Last (GW) &amp; +24h Prognose</h2>
            <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-300 ring-1 ring-emerald-500/25">
              90%-Band
            </span>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={onToggleAllModels}
              className={`rounded-lg px-2.5 py-1 text-[11px] font-medium ring-1 transition ${
                showAllModels
                  ? "bg-purple-500/20 text-purple-300 ring-purple-500/40"
                  : "bg-slate-900 text-slate-400 ring-slate-800 hover:text-white"
              }`}
            >
              {showAllModels ? "Alle Modelle" : "+ PyTorch / HGB"}
            </button>
            <div className="flex rounded-lg bg-slate-950 p-0.5 ring-1 ring-slate-800">
              {[48, 96, 168].map((h) => (
                <button
                  key={h}
                  onClick={() => onHoursChange(h)}
                  className={`rounded-md px-2.5 py-1 text-[11px] font-medium ${
                    hours === h ? "bg-emerald-600 text-white" : "text-slate-400 hover:text-white"
                  }`}
                >
                  {h === 48 ? "2T" : h === 96 ? "4T" : "7T"}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="h-[340px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={combinedChart} margin={{ top: 8, right: 10, left: 0, bottom: 0 }}>
              <defs>
                <linearGradient id="futureBand" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#10b981" stopOpacity={0.28} />
                  <stop offset="100%" stopColor="#10b981" stopOpacity={0.04} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
              <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={34} />
              <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} domain={["auto", "auto"]} unit=" GW" width={54} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Legend wrapperStyle={{ fontSize: 11, paddingTop: 6 }} />
              {splitLabel && (
                <ReferenceLine
                  x={splitLabel}
                  stroke="#10b981"
                  strokeDasharray="4 4"
                  label={{ value: "JETZT → +24h", position: "insideTopRight", fill: "#34d399", fontSize: 10, fontWeight: 600 }}
                />
              )}
              <Area type="monotone" dataKey="band_range" name="90%-Band" stroke="none" fill="url(#futureBand)" />
              <Line type="monotone" dataKey="load_gw" name="Ist" stroke="#f8fafc" strokeWidth={2.4} dot={false} isAnimationActive={false} />
              <Line type="monotone" dataKey="official_gw" name="SMARD" stroke="#38bdf8" strokeWidth={1.7} strokeDasharray="5 4" dot={false} isAnimationActive={false} />
              <Line type="monotone" dataKey="ensemble_gw" name="Ensemble" stroke="#10b981" strokeWidth={2} dot={false} isAnimationActive={false} />
              <Line type="monotone" dataKey="future_gw" name="+24h KI" stroke="#34d399" strokeWidth={2.8} strokeDasharray="6 3" dot={false} isAnimationActive={false} />
              {showAllModels && (
                <Line type="monotone" dataKey="pytorch_gw" name="PyTorch" stroke="#c084fc" strokeWidth={1.6} dot={false} isAnimationActive={false} />
              )}
              {showAllModels && (
                <Line type="monotone" dataKey="hgb_gw" name="HGB" stroke="#f59e0b" strokeWidth={1.6} dot={false} isAnimationActive={false} />
              )}
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Model Ranking + Live Energy Mix & Price */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
          <div className="mb-3 flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-white">Modell-Ranking</h3>
            <div className="flex items-center gap-2">
              {arena.scorecards[0]?.dm_p_value_vs_official != null && (
                <span
                  title="Diebold-Mariano-Signifikanztest gegen die offizielle SMARD-Prognose (p < 0,05 = statistisch signifikant besser)"
                  className="cursor-help rounded-full bg-emerald-500/15 px-2 py-0.5 font-mono text-[10px] font-semibold text-emerald-300"
                >
                  DM p {arena.scorecards[0].dm_p_value_vs_official < 0.001 ? "< 0.001" : `= ${arena.scorecards[0].dm_p_value_vs_official}`}
                </span>
              )}
              <span title="Anzahl ungesehener Teststunden (chronologischer 25-%-Holdout)" className="cursor-help font-mono text-[11px] text-slate-500">
                n = {arena.scorecards[0]?.samples ?? 0}h
              </span>
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-[10px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="py-2 pr-2">Modell</th>
                  <th className="py-2 pr-2" title="Mean Absolute Percentage Error – mittlerer prozentualer Fehler (kleiner = besser)">
                    <span className="cursor-help underline decoration-dotted decoration-slate-600 underline-offset-4">MAPE</span>
                  </th>
                  <th className="py-2 pr-2" title="Mean Absolute Error – mittlerer absoluter Fehler in Gigawatt">
                    <span className="cursor-help underline decoration-dotted decoration-slate-600 underline-offset-4">MAE</span>
                  </th>
                  <th className="py-2 pr-2" title="95.-Perzentil des absoluten Fehlers (Ausreißer-Risiko)">
                    <span className="cursor-help underline decoration-dotted decoration-slate-600 underline-offset-4">P95</span>
                  </th>
                  <th className="py-2" title="Bestimmtheitsmaß (1,0 = perfekte Abbildung der Stromlast)">
                    <span className="cursor-help underline decoration-dotted decoration-slate-600 underline-offset-4">R²</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/50">
                {arena.scorecards.map((c, idx) => (
                  <tr key={c.model_name} className={idx === 0 ? "bg-emerald-500/8" : ""}>
                    <td className="py-2 pr-2 font-medium text-slate-100">
                      {idx === 0 && <span className="mr-1 text-emerald-400">★</span>}
                      {c.label}
                    </td>
                    <td className="py-2 pr-2">
                      <div className="flex items-center gap-2">
                        <span className="w-11 font-mono font-semibold text-white">{c.mape_pct}%</span>
                        <div className="hidden h-1.5 w-14 overflow-hidden rounded-full bg-slate-800 sm:block">
                          <div
                            className={`h-full rounded-full ${idx <= 1 ? "bg-emerald-400" : idx <= 3 ? "bg-sky-400" : "bg-slate-500"}`}
                            style={{ width: `${Math.min(100, (c.mape_pct / maxMape) * 100)}%` }}
                          />
                        </div>
                      </div>
                    </td>
                    <td className="py-2 pr-2 font-mono text-slate-300">{(c.mae_mwh / 1000).toFixed(2)} GW</td>
                    <td className="py-2 pr-2 font-mono text-amber-300/90">{(c.p95_error_mwh / 1000).toFixed(2)} GW</td>
                    <td className="py-2 font-mono text-emerald-300">{c.r2_score}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 border-t border-slate-800/70 pt-2.5 text-[11px] text-slate-500">
            <span className="font-semibold text-slate-400">Limitationen:</span> keine Werks-Fahrpläne · 1 Jahr getestet · 88 % Band-Coverage · März/Okt schwächer
          </p>
        </div>

        <div className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
          {mix && (
            <div>
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-sm font-semibold text-white">Live-Strommix</h3>
                <span className="font-mono text-xs text-emerald-300">
                  {mix.renewable_share_pct}% Grün · {mix.total_load_gw} GW
                </span>
              </div>
              <div className="flex h-3 w-full overflow-hidden rounded-full bg-slate-800">
                <div style={{ width: `${(mix.wind_onshore_gw / mixTotal) * 100}%` }} className="bg-sky-400" title={`Wind Onshore: ${mix.wind_onshore_gw} GW`} />
                <div style={{ width: `${(mix.wind_offshore_gw / mixTotal) * 100}%` }} className="bg-indigo-400" title={`Wind Offshore: ${mix.wind_offshore_gw} GW`} />
                <div style={{ width: `${(mix.solar_gw / mixTotal) * 100}%` }} className="bg-amber-400" title={`Solar: ${mix.solar_gw} GW`} />
                <div style={{ width: `${(mix.conventional_gw / mixTotal) * 100}%` }} className="bg-slate-600" title={`Residuallast: ${mix.conventional_gw} GW`} />
              </div>
              <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-slate-400">
                <span className="inline-flex items-center gap-1"><Wind className="h-3 w-3 text-sky-400" />Wind On {mix.wind_onshore_gw} GW</span>
                <span className="inline-flex items-center gap-1"><Wind className="h-3 w-3 text-indigo-400" />Offshore {mix.wind_offshore_gw} GW</span>
                <span className="inline-flex items-center gap-1"><Sun className="h-3 w-3 text-amber-400" />Solar {mix.solar_gw} GW</span>
                <span
                  title="Residuallast = verbleibender Strombedarf ohne Wind & Solar (konventionelle Kraftwerke / Importe)"
                  className="inline-flex cursor-help items-center gap-1"
                >
                  <Flame className="h-3 w-3 text-slate-400" />Restlast {mix.conventional_gw} GW
                </span>
              </div>
            </div>
          )}

          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
              EPEX (€/MWh) &amp; Grünstrom (%)
            </h3>
            <div className="h-44 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={histPoints}>
                  <defs>
                    <linearGradient id="renewFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#10b981" stopOpacity={0.32} />
                      <stop offset="100%" stopColor="#10b981" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                  <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={35} />
                  <YAxis yAxisId="left" tick={{ fill: "#f59e0b", fontSize: 10 }} width={36} />
                  <YAxis yAxisId="right" orientation="right" domain={[0, 100]} tick={{ fill: "#10b981", fontSize: 10 }} unit="%" width={38} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Area yAxisId="right" type="monotone" dataKey="renewable_share_pct" name="Grün (%)" stroke="#10b981" fill="url(#renewFill)" isAnimationActive={false} />
                  <Line yAxisId="left" type="monotone" dataKey="price_eur_mwh" name="EPEX (€)" stroke="#f59e0b" strokeWidth={2} dot={false} isAnimationActive={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      </div>

      {/* EPEX Intraday Price Heatmap (Weekday x 00-23h) */}
      {arena.price_heatmap.length > 0 && (
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h3 className="inline-flex items-center gap-1.5 text-sm font-semibold text-white">
              <Zap className="h-3.5 w-3.5 fill-amber-300 text-amber-300" />
              EPEX Preis-Heatmap (Ø €/MWh · MEZ)
            </h3>
            <div className="flex items-center gap-2 text-[10px] text-slate-400">
              <span>{Math.round(minHeat)} €</span>
              <span className="h-2 w-20 rounded-full bg-gradient-to-r from-emerald-500/70 via-amber-500/60 to-rose-500/80" />
              <span>{Math.round(maxHeat)} €</span>
            </div>
          </div>
          <div className="overflow-x-auto">
            <div className="min-w-[660px]">
              <div className="mb-1 grid grid-cols-[36px_repeat(24,minmax(0,1fr))] gap-1 text-center font-mono text-[9px] text-slate-500">
                <span />
                {Array.from({ length: 24 }, (_, h) => (
                  <span key={h}>{String(h).padStart(2, "0")}</span>
                ))}
              </div>
              <div className="space-y-1">
                {days.map((dayLabel, dIdx) => (
                  <div key={dayLabel} className="grid grid-cols-[36px_repeat(24,minmax(0,1fr))] items-center gap-1">
                    <span className="text-[11px] font-medium text-slate-400">{dayLabel}</span>
                    {Array.from({ length: 24 }, (_, h) => {
                      const cell = heatLookup.get(`${dIdx}-${h}`);
                      const price = cell?.price ?? 0;
                      return (
                        <div
                          key={h}
                          title={cell ? `${dayLabel} ${String(h).padStart(2, "0")}:00 · Ø ${price} €/MWh · ${cell.load} GW` : "–"}
                          style={{ backgroundColor: cell ? priceHeatColor(price, minHeat, maxHeat) : "#0f172a" }}
                          className="flex h-6 items-center justify-center rounded font-mono text-[9px] font-medium text-white/90 transition hover:ring-1 hover:ring-white/60"
                        >
                          {cell ? Math.round(price) : ""}
                        </div>
                      );
                    })}
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

import {
  Area,
  AreaChart,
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
    const lastHist = histPoints[histPoints.length - 1];
    lastHist.future_gw = lastHist.load_gw;
  }

  const combinedChart = [...histPoints, ...futurePoints];

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-white">
              Stromverbrauch (GW): Ist vs. SMARD vs. +24h KI-Vorhersage
            </h2>
            <p className="text-xs text-slate-400">
              Links: Backtest · Rechts von „JETZT“: 24h-Prognose mit 90%-Korridor &amp; DE-Feiertagskalender
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={onToggleAllModels}
              className={`rounded-lg px-2.5 py-1 text-xs font-medium ring-1 ${
                showAllModels
                  ? "bg-purple-500/20 text-purple-300 ring-purple-500/40"
                  : "bg-slate-800/80 text-slate-400 ring-slate-700 hover:text-white"
              }`}
            >
              {showAllModels ? "Alle Modelle: AN" : "+ PyTorch / HGB einzeln"}
            </button>
            <div className="flex rounded-lg bg-slate-950 p-0.5 ring-1 ring-slate-800">
              {[48, 96, 168].map((h) => (
                <button
                  key={h}
                  onClick={() => onHoursChange(h)}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                    hours === h ? "bg-emerald-600 text-white" : "text-slate-400 hover:text-white"
                  }`}
                >
                  {h === 48 ? "2T" : h === 96 ? "4T" : "7T"}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="h-[360px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={combinedChart} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
              <defs>
                <linearGradient id="futureBand" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#10b981" stopOpacity={0.28} />
                  <stop offset="100%" stopColor="#10b981" stopOpacity={0.05} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
              <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 11 }} minTickGap={34} />
              <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} domain={["auto", "auto"]} unit=" GW" width={58} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Legend wrapperStyle={{ fontSize: 12, paddingTop: 8 }} />
              {splitLabel && (
                <ReferenceLine
                  x={splitLabel}
                  stroke="#10b981"
                  strokeDasharray="4 4"
                  label={{
                    value: "JETZT → +24h",
                    position: "insideTopRight",
                    fill: "#34d399",
                    fontSize: 11,
                    fontWeight: 600,
                  }}
                />
              )}
              <Area
                type="monotone"
                dataKey="band_range"
                name="90%-Prognoseband"
                stroke="none"
                fill="url(#futureBand)"
              />
              <Line
                type="monotone"
                dataKey="load_gw"
                name="Ist-Verbrauch"
                stroke="#f8fafc"
                strokeWidth={2.5}
                dot={false}
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="official_gw"
                name="SMARD-Prognose"
                stroke="#38bdf8"
                strokeWidth={1.8}
                strokeDasharray="5 4"
                dot={false}
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="ensemble_gw"
                name="Ensemble (Backtest)"
                stroke="#10b981"
                strokeWidth={2.2}
                dot={false}
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="future_gw"
                name="+24h Vorhersage"
                stroke="#34d399"
                strokeWidth={3}
                strokeDasharray="6 3"
                dot={false}
                isAnimationActive={false}
              />
              {showAllModels && (
                <Line
                  type="monotone"
                  dataKey="pytorch_gw"
                  name="PyTorch Residual-Netz"
                  stroke="#c084fc"
                  strokeWidth={1.6}
                  dot={false}
                  isAnimationActive={false}
                />
              )}
              {showAllModels && (
                <Line
                  type="monotone"
                  dataKey="hgb_gw"
                  name="HistGradientBoosting"
                  stroke="#f59e0b"
                  strokeWidth={1.6}
                  dot={false}
                  isAnimationActive={false}
                />
              )}
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">Modell-Ranking (gleiches Testfenster)</h3>
            <span className="text-[11px] text-slate-400">kleinerer Fehler = besser</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-[11px] text-slate-400">
                <tr>
                  <th className="py-2 pr-2">Modell</th>
                  <th className="py-2 pr-2">MAPE</th>
                  <th className="py-2 pr-2">MAE (GW)</th>
                  <th className="py-2">R²</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {arena.scorecards.map((c, idx) => (
                  <tr key={c.model_name} className={idx === 0 ? "bg-emerald-500/10" : ""}>
                    <td className="py-2.5 pr-2 font-medium text-slate-100">
                      {idx === 0 && <span className="mr-1.5 text-emerald-400">★</span>}
                      {c.label}
                    </td>
                    <td className="py-2.5 pr-2 font-mono font-semibold text-white">{c.mape_pct} %</td>
                    <td className="py-2.5 pr-2 font-mono text-slate-300">{(c.mae_mwh / 1000).toFixed(2)} GW</td>
                    <td className="py-2.5 font-mono text-emerald-300">{c.r2_score}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="mb-4 text-sm font-semibold text-white">Strompreis (€/MWh) &amp; Erneuerbare (%)</h3>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={histPoints}>
                <defs>
                  <linearGradient id="renewFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#10b981" stopOpacity={0.35} />
                    <stop offset="100%" stopColor="#10b981" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={35} />
                <YAxis yAxisId="left" tick={{ fill: "#f59e0b", fontSize: 10 }} width={40} />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  domain={[0, 100]}
                  tick={{ fill: "#10b981", fontSize: 10 }}
                  unit="%"
                  width={42}
                />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Area
                  yAxisId="right"
                  type="monotone"
                  dataKey="renewable_share_pct"
                  name="Erneuerbare (%)"
                  stroke="#10b981"
                  fill="url(#renewFill)"
                  isAnimationActive={false}
                />
                <Line
                  yAxisId="left"
                  type="monotone"
                  dataKey="price_eur_mwh"
                  name="Strompreis (€/MWh)"
                  stroke="#f59e0b"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}

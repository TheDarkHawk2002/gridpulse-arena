import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { StockImpactResponse, StockSeriesPoint } from "../api";
import { TOOLTIP_STYLE } from "../utils/format";

interface StocksTabProps {
  stockImpact: StockImpactResponse;
  selectedTicker: string;
  onSelectTicker: (ticker: string) => void;
  stockSeries: StockSeriesPoint[];
}

export function StocksTab({ stockImpact, selectedTicker, onSelectTicker, stockSeries }: StocksTabProps) {
  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-sm font-semibold text-white">{selectedTicker} vs. EPEX</h2>
            <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-[11px] font-medium text-slate-300">
              Backtest {stockImpact.backtest_hit_rate_pct}% · Rauschen · Keine Anlageberatung
            </span>
          </div>
          <div className="flex flex-wrap gap-1">
            {stockImpact.items.map((it) => (
              <button
                key={it.ticker}
                onClick={() => onSelectTicker(it.ticker)}
                className={`rounded-lg px-2.5 py-1 text-xs font-medium ${
                  selectedTicker === it.ticker
                    ? "bg-indigo-600 text-white"
                    : "bg-slate-900 text-slate-400 ring-1 ring-slate-800 hover:text-white"
                }`}
              >
                {it.company_name.split(" ")[0]}
              </button>
            ))}
          </div>
        </div>

        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={stockSeries}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
              <XAxis dataKey="trade_date" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={20} />
              <YAxis yAxisId="left" domain={["auto", "auto"]} tick={{ fill: "#818cf8", fontSize: 10 }} unit="€" />
              <YAxis yAxisId="right" orientation="right" tick={{ fill: "#f59e0b", fontSize: 10 }} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Line yAxisId="left" type="monotone" dataKey="close_price" name={`${selectedTicker} (€)`} stroke="#818cf8" strokeWidth={2.4} dot={false} isAnimationActive={false} />
              <Area yAxisId="right" type="monotone" dataKey="avg_price_eur_mwh" name="EPEX (€/MWh)" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.14} isAnimationActive={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
        <h3 className="mb-3 text-sm font-semibold text-white">Event-Study</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-[10px] uppercase tracking-wider text-slate-500">
              <tr>
                <th className="py-2 pr-3">Aktie</th>
                <th className="py-2 pr-3">Kurs</th>
                <th className="py-2 pr-3" title="Pearson-Korrelation zwischen täglichem EPEX-Strompreis und Tagesrendite">
                  <span className="cursor-help underline decoration-dotted decoration-slate-600 underline-offset-4">Korr.</span>
                </th>
                <th className="py-2 pr-3" title="Durchschnittliche Kursreaktion 1 Handelstag nach einer Strompreis-Spitze">
                  <span className="cursor-help underline decoration-dotted decoration-slate-600 underline-offset-4">T+1</span>
                </th>
                <th className="py-2 pr-3" title="Durchschnittliche Kursreaktion 3 Handelstage nach einer Strompreis-Spitze">
                  <span className="cursor-help underline decoration-dotted decoration-slate-600 underline-offset-4">T+3</span>
                </th>
                <th className="py-2">Signal</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/50">
              {stockImpact.items.map((s) => (
                <tr key={s.ticker}>
                  <td className="py-2.5 pr-3 font-semibold text-white">
                    {s.company_name} <span className="font-normal text-slate-500">{s.ticker}</span>
                  </td>
                  <td className="py-2.5 pr-3 font-mono text-white">{s.latest_close.toFixed(2)} €</td>
                  <td className="py-2.5 pr-3 font-mono text-slate-300">
                    {s.corr_with_price != null ? s.corr_with_price.toFixed(3) : "–"}
                  </td>
                  <td className="py-2.5 pr-3 font-mono">
                    {s.avg_return_1d_after_price_spike != null
                      ? `${s.avg_return_1d_after_price_spike >= 0 ? "+" : ""}${s.avg_return_1d_after_price_spike.toFixed(2)}%`
                      : "–"}
                  </td>
                  <td className="py-2.5 pr-3 font-mono">
                    {s.avg_return_3d_after_price_spike != null
                      ? `${s.avg_return_3d_after_price_spike >= 0 ? "+" : ""}${s.avg_return_3d_after_price_spike.toFixed(2)}%`
                      : "–"}
                  </td>
                  <td className="py-2.5">
                    <span className="rounded-full bg-slate-800 px-2 py-0.5 text-[10px] text-slate-300">
                      {s.signal_strength}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

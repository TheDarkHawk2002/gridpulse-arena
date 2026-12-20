import { useState } from "react";
import type { AnomalyItem } from "../api";
import { fmtTime } from "../utils/format";

interface AnomaliesTabProps {
  anomalies: AnomalyItem[];
}

export function AnomaliesTab({ anomalies }: AnomaliesTabProps) {
  const [filterType, setFilterType] = useState<string>("ALL");
  const types = Array.from(new Set(anomalies.map((a) => a.event_type)));
  const visible = filterType === "ALL" ? anomalies : anomalies.filter((a) => a.event_type === filterType);

  return (
    <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-white">Netz-Anomalien</h2>
          <p className="text-[11px] text-slate-500">
            Neueste {anomalies.length} Ereignisse · Dunkelflaute &lt;20 % Grünstrom · Preisspitze ≥ P95
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <button
            onClick={() => setFilterType("ALL")}
            className={`rounded-lg px-2.5 py-1 text-[11px] font-medium ${
              filterType === "ALL" ? "bg-emerald-600 text-white" : "bg-slate-950 text-slate-400 ring-1 ring-slate-800 hover:text-white"
            }`}
          >
            Alle ({anomalies.length})
          </button>
          {types.map((t) => (
            <button
              key={t}
              onClick={() => setFilterType(t)}
              className={`rounded-lg px-2.5 py-1 text-[11px] font-medium ${
                filterType === t ? "bg-emerald-600 text-white" : "bg-slate-950 text-slate-400 ring-1 ring-slate-800 hover:text-white"
              }`}
            >
              {t} ({anomalies.filter((a) => a.event_type === t).length})
            </button>
          ))}
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 text-[10px] uppercase tracking-wider text-slate-500">
            <tr>
              <th className="py-2 pr-3">Zeit (MEZ)</th>
              <th className="py-2 pr-3">Typ</th>
              <th className="py-2 pr-3">Grad</th>
              <th className="py-2 pr-3">Wert</th>
              <th className="py-2">Detail</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/50">
            {visible.map((a, idx) => (
              <tr key={`${a.ts_utc}-${a.event_type}-${idx}`}>
                <td className="py-2 pr-3 font-mono text-slate-400">{fmtTime(a.ts_utc)}</td>
                <td className="py-2 pr-3 font-semibold text-white">{a.event_type}</td>
                <td className="py-2 pr-3">
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                      a.severity === "hoch" ? "bg-rose-500/20 text-rose-300" : "bg-amber-500/20 text-amber-300"
                    }`}
                  >
                    {a.severity}
                  </span>
                </td>
                <td className="py-2 pr-3 font-mono text-slate-200">
                  {a.event_type === "Dunkelflaute"
                    ? `${a.metric_value.toFixed(1)} %`
                    : `${a.metric_value.toFixed(1)} €/MWh`}
                </td>
                <td className="py-2 text-slate-400">{a.description}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

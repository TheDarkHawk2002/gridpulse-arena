import type { AnomalyItem } from "../api";
import { fmtTime } from "../utils/format";

interface AnomaliesTabProps {
  anomalies: AnomalyItem[];
}

export function AnomaliesTab({ anomalies }: AnomaliesTabProps) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
      <h2 className="mb-3 text-sm font-semibold text-white">Erkannte Netz-Anomalien</h2>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 text-[11px] text-slate-400">
            <tr>
              <th className="py-2 pr-3">Zeit (MEZ/MESZ)</th>
              <th className="py-2 pr-3">Typ</th>
              <th className="py-2 pr-3">Schwere</th>
              <th className="py-2 pr-3">Wert</th>
              <th className="py-2">Kurzinfo</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60">
            {anomalies.map((a, idx) => (
              <tr key={`${a.ts_utc}-${a.event_type}-${idx}`}>
                <td className="py-2 pr-3 font-mono text-slate-400">{fmtTime(a.ts_utc)}</td>
                <td className="py-2 pr-3 font-semibold text-white">{a.event_type}</td>
                <td className="py-2 pr-3">
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                      a.severity === "hoch"
                        ? "bg-rose-500/20 text-rose-300"
                        : "bg-amber-500/20 text-amber-300"
                    }`}
                  >
                    {a.severity}
                  </span>
                </td>
                <td className="py-2 pr-3 font-mono text-slate-200">{a.metric_value}</td>
                <td className="py-2 text-slate-400">{a.description}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

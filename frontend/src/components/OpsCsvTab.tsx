import type { CsvAnalysisResponse, OpsStatusResponse } from "../api";
import { fmtTime } from "../utils/format";

interface OpsCsvTabProps {
  ops: OpsStatusResponse | null;
  csvResult: CsvAnalysisResponse | null;
  onUploadCsv: (file: File) => void;
  onSampleCsv: () => void;
}

const ADRS = [
  ["ADR-001", "PostgreSQL 16 + SQL-Views statt CSV"],
  ["ADR-002", "Deterministisches ML + Read-Only KI-Agent"],
  ["ADR-003", "FastAPI + Pydantic v2 + modulare APIRouter"],
  ["ADR-004", "Docker Compose + Kubernetes CronJob"],
  ["ADR-005", "Ehrliche Aktien-Event-Study statt Hype"],
  ["ADR-006", "PyTorch, Prometheus & Playwright E2E"],
  ["ADR-007", "HiGHS LP BESS-Optimierung, DE-Feiertage & Code-Splitting"],
] as const;

export function OpsCsvTab({ ops, csvResult, onUploadCsv, onSampleCsv }: OpsCsvTabProps) {
  return (
    <div className="space-y-6">
      {ops && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="text-[11px] uppercase tracking-wider text-slate-400">SMARD Feed-Status</div>
            <div className="mt-1.5 flex items-center gap-2">
              <span
                className={`h-2.5 w-2.5 rounded-full ${
                  ops.feed_status === "healthy" ? "bg-emerald-400" : "bg-amber-400"
                }`}
              />
              <span className="text-lg font-bold capitalize text-white">{ops.feed_status}</span>
            </div>
            <div className="mt-1 text-xs text-slate-400">Alter: {ops.freshness_hours} Std.</div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="text-[11px] uppercase tracking-wider text-slate-400">Daten-Vollstaendigkeit</div>
            <div className="mt-1.5 text-lg font-bold text-white">
              {(100 - ops.missing_hours_pct).toFixed(1)} %
            </div>
            <div className="mt-1 text-xs text-slate-400">Luecken: {ops.missing_hours_pct} %</div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="text-[11px] uppercase tracking-wider text-slate-400">Model-Drift (72h vs. Base)</div>
            <div className="mt-1.5 text-lg font-bold capitalize text-emerald-300">
              {ops.drift_status} ({ops.drift_ratio}x)
            </div>
            <div className="mt-1 text-xs text-slate-400">
              72h: {ops.recent_7d_mae_gw} GW · Base: {ops.baseline_mae_gw} GW
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="text-[11px] uppercase tracking-wider text-slate-400">Signal-Audit-Log</div>
            <div className="mt-1.5 text-lg font-bold text-white">{ops.audit_log.length} Laeufe</div>
            <div className="mt-1 text-xs text-slate-400">PostgreSQL JSONB (REMIT-Style)</div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <h2 className="text-sm font-semibold text-white">Eigene Zeitreihen-CSV testen</h2>
          <div className="mt-4 flex flex-wrap gap-2.5">
            <label className="cursor-pointer rounded-xl border border-slate-700 bg-slate-800 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-700">
              CSV hochladen
              <input
                type="file"
                accept=".csv"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) onUploadCsv(f);
                }}
              />
            </label>
            <button
              onClick={onSampleCsv}
              className="rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-500"
            >
              1-Klick Beispiel-CSV testen
            </button>
          </div>

          {csvResult && (
            <div className="mt-4 grid grid-cols-3 gap-3 rounded-xl border border-slate-800 bg-slate-950 p-4 font-mono text-xs">
              <div>
                <div className="text-[10px] text-slate-500">Baseline MAE</div>
                <div className="mt-1 text-base font-bold text-white">{csvResult.mae_baseline}</div>
              </div>
              <div>
                <div className="text-[10px] text-slate-500">ML Ridge MAE</div>
                <div className="mt-1 text-base font-bold text-emerald-400">{csvResult.mae_ml_model}</div>
              </div>
              <div>
                <div className="text-[10px] text-slate-500">Verbesserung</div>
                <div className="mt-1 text-base font-bold text-sky-400">+{csvResult.improvement_pct} %</div>
              </div>
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <h2 className="text-sm font-semibold text-white">Architektur (7 ADRs)</h2>
          <div className="mt-3 grid grid-cols-1 gap-2 text-xs text-slate-300">
            {ADRS.map(([id, text]) => (
              <div key={id} className="rounded-lg bg-slate-950 px-3 py-2">
                <strong className="text-white">{id}:</strong> {text}
              </div>
            ))}
          </div>
        </div>
      </div>

      {ops && ops.audit_log.length > 0 && (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <h2 className="mb-3 text-sm font-semibold text-white">Letzte KI-Signal-Audit-Laeufe (PostgreSQL)</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-[11px] text-slate-400">
                <tr>
                  <th className="py-2 pr-3">ID</th>
                  <th className="py-2 pr-3">Zeit (MEZ/MESZ)</th>
                  <th className="py-2 pr-3">Modus</th>
                  <th className="py-2 pr-3">Latenz</th>
                  <th className="py-2">Anfrage</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {ops.audit_log.map((row) => (
                  <tr key={row.id}>
                    <td className="py-2 pr-3 font-mono text-slate-400">#{row.id}</td>
                    <td className="py-2 pr-3 font-mono text-slate-300">{fmtTime(row.created_at)}</td>
                    <td className="py-2 pr-3 font-mono text-emerald-300">{row.mode}</td>
                    <td className="py-2 pr-3 font-mono text-slate-300">{row.latency_ms} ms</td>
                    <td className="py-2 text-slate-400">{row.question_preview}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

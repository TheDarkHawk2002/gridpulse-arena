import type { CsvAnalysisResponse, OpsStatusResponse } from "../api";
import { fmtTime } from "../utils/format";

interface OpsCsvTabProps {
  ops: OpsStatusResponse | null;
  csvResult: CsvAnalysisResponse | null;
  onUploadCsv: (file: File) => void;
  onSampleCsv: () => void;
}

const ADRS = [
  ["ADR-001", "PostgreSQL 16 + SQL-Views"],
  ["ADR-002", "ML + Read-Only KI-Agent"],
  ["ADR-003", "FastAPI + Pydantic + Router"],
  ["ADR-004", "Docker + K8s CronJob"],
  ["ADR-005", "Ehrliche Event-Study"],
  ["ADR-006", "PyTorch, Prometheus, E2E"],
  ["ADR-007", "HiGHS LP, Feiertage, Chunks"],
] as const;

export function OpsCsvTab({ ops, csvResult, onUploadCsv, onSampleCsv }: OpsCsvTabProps) {
  return (
    <div className="space-y-5">
      {ops && (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-4">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">SMARD Feed</div>
            <div className="mt-1.5 flex items-center gap-2">
              <span className={`h-2.5 w-2.5 rounded-full ${ops.feed_status === "healthy" ? "bg-emerald-400" : "bg-amber-400"}`} />
              <span className="text-lg font-bold capitalize text-white">{ops.feed_status}</span>
            </div>
            <div className="mt-1 text-[11px] text-slate-400">Alter {ops.freshness_hours}h</div>
          </div>

          <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-4">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Daten</div>
            <div className="mt-1.5 text-lg font-bold text-white">{(100 - ops.missing_hours_pct).toFixed(1)} %</div>
            <div className="mt-1 text-[11px] text-slate-400">{ops.missing_hours_pct}% Lücken</div>
          </div>

          <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-4">
            <div
              title="Verhältnis des letzten 72h-Fehlers zur Test-Baseline (< 1,0× = besser/stabil, > 1,25× = Drift)"
              className="cursor-help text-[10px] font-semibold uppercase tracking-wider text-slate-400 underline decoration-dotted decoration-slate-600 underline-offset-4"
            >
              Model-Drift
            </div>
            <div className="mt-1.5 text-lg font-bold text-emerald-300">
              <span className="capitalize">{ops.drift_status.replace("erhoeht", "erhöht")}</span>{" "}
              <span className="font-mono text-base">({ops.drift_ratio}×)</span>
            </div>
            <div className="mt-1 text-[11px] text-slate-400">
              72h {ops.recent_7d_mae_gw} · Base {ops.baseline_mae_gw} GW
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-4">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Audit-Log</div>
            <div className="mt-1.5 text-lg font-bold text-white">
              {ops.audit_log_total ?? ops.audit_log.length} Läufe
            </div>
            <div className="mt-1 text-[11px] text-slate-400">
              Letzte {ops.audit_log.length} angezeigt · JSONB
            </div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
          <h2 className="text-sm font-semibold text-white">CSV-Sandbox</h2>
          <p className="mt-0.5 text-[11px] text-slate-500">
            Testet ML-Lastprognose gegen 24h-Baseline auf eigener CSV (max. 2 MB)
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            <label className="cursor-pointer rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800">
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
              1-Klick Beispiel-CSV
            </button>
          </div>

          {csvResult && (
            <div className="mt-4 grid grid-cols-3 gap-3 rounded-xl border border-slate-800 bg-slate-950 p-3.5 font-mono text-xs">
              <div>
                <div className="text-[10px] text-slate-500">Baseline</div>
                <div className="mt-1 text-base font-bold text-white">{csvResult.mae_baseline}</div>
              </div>
              <div>
                <div className="text-[10px] text-slate-500">ML Ridge MAE</div>
                <div className="mt-1 text-base font-bold text-emerald-400">{csvResult.mae_ml_model}</div>
              </div>
              <div>
                <div className="text-[10px] text-slate-500">Gain</div>
                <div className="mt-1 text-base font-bold text-sky-400">+{csvResult.improvement_pct}%</div>
              </div>
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
          <h2 className="text-sm font-semibold text-white">Architektur (7 ADRs)</h2>
          <div className="mt-3 grid grid-cols-1 gap-1.5 text-xs text-slate-300 sm:grid-cols-2">
            {ADRS.map(([id, text]) => (
              <div key={id} className="rounded-lg bg-slate-950 px-3 py-2">
                <strong className="text-white">{id}:</strong> {text}
              </div>
            ))}
          </div>
        </div>
      </div>

      {ops && ops.audit_log.length > 0 && (
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
          <h2 className="mb-3 text-sm font-semibold text-white">Signal-Audit-Log (PostgreSQL)</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-[10px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="py-2 pr-3">ID</th>
                  <th className="py-2 pr-3">Zeit</th>
                  <th className="py-2 pr-3">Modus</th>
                  <th className="py-2 pr-3">Latenz</th>
                  <th className="py-2">Anfrage</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/50">
                {ops.audit_log.map((row) => (
                  <tr key={row.id}>
                    <td className="py-2 pr-3 font-mono text-slate-500">#{row.id}</td>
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

import { ArrowUpRight, Bot, Download } from "lucide-react";
import type { AgentReport } from "../api";
import { downloadFile, PRESET_QUESTIONS } from "../utils/format";

interface AgentTabProps {
  question: string;
  onQuestionChange: (q: string) => void;
  onRunAgent: (q?: string) => void;
  loading: boolean;
  report: AgentReport | null;
}

export function AgentTab({ question, onQuestionChange, onRunAgent, loading, report }: AgentTabProps) {
  function handleExportJson() {
    if (!report) return;
    downloadFile("gridpulse_agent_report.json", JSON.stringify(report, null, 2), "application/json;charset=utf-8");
  }

  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
        <div className="flex flex-wrap items-center gap-2">
          {PRESET_QUESTIONS.map((pq) => (
            <button
              key={pq.label}
              onClick={() => {
                onQuestionChange(pq.query);
                onRunAgent(pq.query);
              }}
              className="rounded-lg border border-slate-800 bg-slate-950 px-3 py-1 text-xs font-medium text-slate-300 hover:border-emerald-500/50 hover:text-white"
            >
              {pq.label}
            </button>
          ))}
        </div>

        <div className="mt-3 flex flex-col gap-2.5 sm:flex-row">
          <input
            value={question}
            onChange={(e) => onQuestionChange(e.target.value)}
            className="flex-1 rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-2 text-sm text-white focus:border-emerald-500 focus:outline-none"
          />
          <button
            onClick={() => onRunAgent()}
            disabled={loading}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 px-5 py-2 text-sm font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
          >
            <Bot className="h-4 w-4" />
            {loading ? "Läuft..." : "Agent starten"}
          </button>
        </div>
      </div>

      {report && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
              <div className="mb-3 flex items-center justify-between gap-2 text-xs">
                <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 font-mono text-[11px] text-emerald-300">
                  {report.mode}
                </span>
                <div className="flex items-center gap-3">
                  <span className="font-mono text-slate-400">
                    {report.latency_ms} ms · ${report.estimated_cost_usd.toFixed(4)}
                  </span>
                  <button
                    onClick={handleExportJson}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2 py-0.5 text-[11px] text-slate-300 hover:text-white"
                  >
                    <Download className="h-3 w-3" /> JSON
                  </button>
                </div>
              </div>
              <p className="text-sm leading-relaxed text-white">{report.summary}</p>
              <ul className="mt-3 space-y-1 text-xs text-slate-300">
                {report.key_findings.map((kf, idx) => (
                  <li key={idx} className="flex gap-2">
                    <ArrowUpRight className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                    <span>{kf}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {report.stock_impact_guesses.map((g) => (
                <div key={g.ticker} className="rounded-xl border border-slate-800/90 bg-slate-900/65 p-3.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-white">{g.company_name}</span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        g.direction === "leicht positiv"
                          ? "bg-emerald-500/20 text-emerald-300"
                          : g.direction === "leicht negativ"
                            ? "bg-rose-500/20 text-rose-300"
                            : "bg-slate-800 text-slate-300"
                      }`}
                    >
                      {g.direction}
                    </span>
                  </div>
                  <p className="mt-1.5 text-[11px] leading-relaxed text-slate-400">{g.rationale}</p>
                </div>
              ))}
            </div>
            <p className="text-[11px] text-slate-500">{report.disclaimer}</p>
          </div>

          <div className="rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5">
            <h3 className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Read-Only Tool-Trace
            </h3>
            <div className="space-y-2.5">
              {report.tool_trace.map((step) => (
                <div key={step.step} className="rounded-xl border border-slate-800 bg-slate-950 p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-semibold text-emerald-400">
                      #{step.step} {step.tool_name}()
                    </span>
                    <span className="font-mono text-[10px] text-slate-500">{step.duration_ms} ms</span>
                  </div>
                  <div className="mt-1.5 truncate font-mono text-[10px] text-slate-400">
                    {step.result_summary}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

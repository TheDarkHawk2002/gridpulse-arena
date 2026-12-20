import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bot,
  Database,
  RefreshCw,
  TrendingUp,
  Upload,
  Zap,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  api,
  type AgentReport,
  type AnomalyItem,
  type ArenaCompareResponse,
  type CsvAnalysisResponse,
  type HealthResponse,
  type StockImpactResponse,
  type StockSeriesPoint,
} from "./api";

type TabId = "arena" | "stocks" | "agent" | "anomalies" | "csv";

const PRESET_QUESTIONS = [
  "Analysiere die aktuellen Strompreis-Anomalien, vergleiche das ML-Modell mit der offiziellen Prognose und gib eine ehrliche Einschaetzung zu Energie-Aktien.",
  "Wie stark reagieren RWE und BASF historisch auf Strompreis-Spitzen und wie zuverlaessig ist das Signal?",
  "Wo liegt unser Gradient-Boosting-Modell besser oder schlechter als die offizielle SMARD-Prognose?",
];

function fmtShortDate(iso: string) {
  const d = new Date(iso);
  return `${d.getDate().toString().padStart(2, "0")}.${(d.getMonth() + 1)
    .toString()
    .padStart(2, "0")} ${d.getHours().toString().padStart(2, "0")}h`;
}

export default function App() {
  const [tab, setTab] = useState<TabId>("arena");
  const [hours, setHours] = useState<number>(168);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [arena, setArena] = useState<ArenaCompareResponse | null>(null);
  const [anomalies, setAnomalies] = useState<AnomalyItem[]>([]);
  const [stockImpact, setStockImpact] = useState<StockImpactResponse | null>(null);
  const [selectedTicker, setSelectedTicker] = useState<string>("RWE.DE");
  const [stockSeries, setStockSeries] = useState<StockSeriesPoint[]>([]);
  const [agentQuestion, setAgentQuestion] = useState<string>(PRESET_QUESTIONS[0]);
  const [agentReport, setAgentReport] = useState<AgentReport | null>(null);
  const [csvResult, setCsvResult] = useState<CsvAnalysisResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [syncing, setSyncing] = useState<boolean>(false);
  const [agentLoading, setAgentLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  async function loadAll(selectedHours = hours) {
    setLoading(true);
    setError(null);
    try {
      const [h, a, an, st] = await Promise.all([
        api.health(),
        api.arenaCompare(selectedHours),
        api.anomalies(50),
        api.stocksImpact(),
      ]);
      setHealth(h);
      setArena(a);
      setAnomalies(an);
      setStockImpact(st);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Backend nicht erreichbar");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadAll(hours);
  }, [hours]);

  useEffect(() => {
    void api
      .stocksSeries(selectedTicker)
      .then(setStockSeries)
      .catch(() => setStockSeries([]));
  }, [selectedTicker, health?.stock_rows]);

  async function handleSync() {
    setSyncing(true);
    setError(null);
    try {
      await api.sync();
      await loadAll(hours);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Sync fehlgeschlagen");
    } finally {
      setSyncing(false);
    }
  }

  async function handleRunAgent(q = agentQuestion) {
    setAgentLoading(true);
    setError(null);
    try {
      const rep = await api.runAgent(q);
      setAgentReport(rep);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Agent-Fehler");
    } finally {
      setAgentLoading(false);
    }
  }

  async function handleSampleCsv() {
    const lines = ["hour_idx,load_mwh"];
    for (let i = 0; i < 48; i++) {
      const val = Math.round(52000 + 8500 * Math.sin((i - 6) * (Math.PI / 12)) + (i % 5) * 240);
      lines.push(`${i},${val}`);
    }
    const blob = new Blob([lines.join("\n")], { type: "text/csv" });
    const file = new File([blob], "beispiel_stromlast_48h.csv", { type: "text/csv" });
    try {
      const res = await api.analyzeCsv(file);
      setCsvResult(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "CSV-Analyse fehlgeschlagen");
    }
  }

  const chartPoints =
    arena?.points.map((p) => ({
      ...p,
      label: fmtShortDate(p.ts_utc),
    })) ?? [];

  const topScore = arena?.scorecards[0];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/30">
              <Zap className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-tight text-white">GridPulse Arena</h1>
              <p className="text-xs text-slate-400">
                Deutsche SMARD-Energiedaten · ML-Prognose-Duell · Aktien-Impact-Check · KI-Tool-Agent
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <a
              href={`${api.baseUrl}/metrics`}
              target="_blank"
              rel="noreferrer"
              className="rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-300 hover:bg-slate-700"
            >
              Prometheus /metrics
            </a>
            <a
              href={`${api.baseUrl}/docs`}
              target="_blank"
              rel="noreferrer"
              className="rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-300 hover:bg-slate-700"
            >
              Swagger / OpenAPI
            </a>
            <button
              onClick={handleSync}
              disabled={syncing}
              className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} />
              {syncing ? "Synchronisiere..." : "Live-Sync (SMARD + Aktien)"}
            </button>
          </div>
        </div>

        {/* Navigation Tabs */}
        <div className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-6 pb-2">
          {(
            [
              ["arena", "Prognose-Arena (ML vs. SMARD)", Activity],
              ["stocks", "Aktien-Impact & Backtest", TrendingUp],
              ["agent", "KI-Analyse-Agent (Tool-Trace)", Bot],
              ["anomalies", `Anomalie-Explorer (${anomalies.length})`, AlertTriangle],
              ["csv", "CSV-Test & Architektur", Upload],
            ] as const
          ).map(([id, label, Icon]) => (
            <button
              key={id}
              onClick={() => {
                setTab(id);
                setError(null);
              }}
              className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium transition ${
                tab === id
                  ? "bg-slate-800 text-emerald-400 ring-1 ring-emerald-500/40"
                  : "text-slate-400 hover:bg-slate-800/50 hover:text-slate-200"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </button>
          ))}
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 px-6 py-6">
        {error && (
          <div className="rounded-xl border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-sm text-rose-200">
            {error}
          </div>
        )}

        {/* Top KPI Strip */}
        <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Prognose-Sieger (Test-Split)</span>
              <Activity className="h-4 w-4 text-emerald-400" />
            </div>
            <div className="mt-2 text-sm font-semibold text-white">
              {topScore ? topScore.label : "Laedt..."}
            </div>
            <div className="mt-1 text-xs text-emerald-400">
              {topScore ? `MAE: ${topScore.mae_mwh.toLocaleString("de-DE")} MWh (${topScore.mape_pct} %)` : "–"}
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Datenbank-Bestand (PostgreSQL)</span>
              <Database className="h-4 w-4 text-sky-400" />
            </div>
            <div className="mt-2 text-lg font-bold text-white">
              {health ? `${health.energy_rows.toLocaleString("de-DE")} Std.` : "–"}
            </div>
            <div className="mt-1 text-xs text-slate-400">
              {health ? `${health.stock_rows} Aktien-Tage · ${health.prediction_rows} ML-Prognosen` : "–"}
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Erkannte Netz-Anomalien</span>
              <AlertTriangle className="h-4 w-4 text-amber-400" />
            </div>
            <div className="mt-2 text-lg font-bold text-white">{health?.anomaly_rows ?? "–"}</div>
            <div className="mt-1 text-xs text-slate-400">Preisspitzen, Dunkelflauten & Negativpreise</div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Aktien-Backtest (Ehrlichkeits-Check)</span>
              <TrendingUp className="h-4 w-4 text-indigo-400" />
            </div>
            <div className="mt-2 text-lg font-bold text-white">
              {stockImpact?.backtest_hit_rate_pct != null ? `${stockImpact.backtest_hit_rate_pct} %` : "–"}
            </div>
            <div className="mt-1 text-xs text-slate-400">
              {stockImpact ? `${stockImpact.aligned_days} gemeinsame Handelstage (5 DE-Aktien)` : "–"}
            </div>
          </div>
        </section>

        {loading && !arena ? (
          <div className="rounded-xl border border-slate-800 bg-slate-900 p-10 text-center text-sm text-slate-400">
            Lade Live-Daten & ML-Auswertung...
          </div>
        ) : null}

        {/* TAB 1: PROGNOSE-ARENA */}
        {tab === "arena" && arena && (
          <div className="space-y-6">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-semibold text-white">
                    Live-Duell: Echte Netzlast vs. Offizielle SMARD-Prognose vs. Eigenes ML-Modell
                  </h2>
                  <p className="text-xs text-slate-400">{arena.summary_note}</p>
                </div>
                <div className="flex gap-1.5">
                  {[72, 168, 336].map((h) => (
                    <button
                      key={h}
                      onClick={() => setHours(h)}
                      className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                        hours === h
                          ? "bg-emerald-600 text-white"
                          : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                      }`}
                    >
                      {h === 72 ? "3 Tage" : h === 168 ? "7 Tage" : "14 Tage"}
                    </button>
                  ))}
                </div>
              </div>

              <div className="h-80 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartPoints}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 11 }} minTickGap={30} />
                    <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} domain={["auto", "auto"]} />
                    <Tooltip
                      contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", fontSize: 12 }}
                    />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Line
                      type="monotone"
                      dataKey="load_mwh"
                      name="Echte Netzlast (MWh)"
                      stroke="#f8fafc"
                      strokeWidth={2.2}
                      dot={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="official_forecast_mwh"
                      name="Offizielle SMARD-Prognose"
                      stroke="#38bdf8"
                      strokeWidth={1.8}
                      strokeDasharray="4 4"
                      dot={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="ml_hgb_mwh"
                      name="Eigenes ML (HistGradientBoosting)"
                      stroke="#10b981"
                      strokeWidth={2.2}
                      dot={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="ml_pytorch_mwh"
                      name="Eigenes PyTorch-Netz (GridLoadMLP)"
                      stroke="#c084fc"
                      strokeWidth={2.0}
                      dot={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="ml_ridge_mwh"
                      name="Eigenes Linear-Modell (Ridge)"
                      stroke="#f59e0b"
                      strokeWidth={1.5}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Scorecards + Price/Renewables Chart */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
                <h3 className="mb-3 text-sm font-semibold text-white">
                  Modell-Scorecards (identisches ungesehenes Testfenster)
                </h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-800 text-slate-400">
                      <tr>
                        <th className="py-2 pr-3">Modell</th>
                        <th className="py-2 pr-3">MAE (MWh)</th>
                        <th className="py-2 pr-3">RMSE</th>
                        <th className="py-2 pr-3">MAPE</th>
                        <th className="py-2">vs. SMARD</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {arena.scorecards.map((c, idx) => (
                        <tr key={c.model_name} className={idx === 0 ? "bg-emerald-950/30" : ""}>
                          <td className="py-2.5 pr-3 font-medium text-slate-200">{c.label}</td>
                          <td className="py-2.5 pr-3 font-mono text-white">
                            {c.mae_mwh.toLocaleString("de-DE")}
                          </td>
                          <td className="py-2.5 pr-3 font-mono text-slate-300">
                            {c.rmse_mwh.toLocaleString("de-DE")}
                          </td>
                          <td className="py-2.5 pr-3 font-mono text-slate-300">{c.mape_pct} %</td>
                          <td className="py-2.5 font-mono">
                            {c.beats_official_pct == null ? (
                              "–"
                            ) : c.beats_official_pct > 0 ? (
                              <span className="text-emerald-400">+{c.beats_official_pct} % besser</span>
                            ) : c.beats_official_pct < 0 ? (
                              <span className="text-amber-400">{c.beats_official_pct} %</span>
                            ) : (
                              <span className="text-slate-400">Referenz</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
                <h3 className="mb-3 text-sm font-semibold text-white">
                  Day-Ahead-Strompreis (EUR/MWh) & Erneuerbaren-Anteil (%)
                </h3>
                <div className="h-60 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={chartPoints}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={35} />
                      <YAxis yAxisId="left" tick={{ fill: "#f59e0b", fontSize: 10 }} />
                      <YAxis yAxisId="right" orientation="right" domain={[0, 100]} tick={{ fill: "#10b981", fontSize: 10 }} />
                      <Tooltip
                        contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", fontSize: 12 }}
                      />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Area
                        yAxisId="right"
                        type="monotone"
                        dataKey="renewable_share_pct"
                        name="Erneuerbare (%)"
                        stroke="#10b981"
                        fill="#10b981"
                        fillOpacity={0.18}
                      />
                      <Line
                        yAxisId="left"
                        type="monotone"
                        dataKey="price_eur_mwh"
                        name="Strompreis (EUR/MWh)"
                        stroke="#f59e0b"
                        strokeWidth={2}
                        dot={false}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* TAB 2: AKTIEN-IMPACT & BACKTEST */}
        {tab === "stocks" && stockImpact && (
          <div className="space-y-6">
            <div className="rounded-xl border border-indigo-500/30 bg-indigo-950/30 p-4 text-xs leading-relaxed text-indigo-100">
              <div className="font-semibold text-indigo-300">Ehrlicher Realitaets-Check (Event-Study)</div>
              <p className="mt-1">{stockImpact.honest_conclusion}</p>
              <p className="mt-2 text-[11px] text-slate-400">{stockImpact.disclaimer}</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-sm font-semibold text-white">
                    Aktienkurs vs. taeglicher deutscher Strompreis ({selectedTicker})
                  </h2>
                  <p className="text-xs text-slate-400">
                    Waehle eine Energie- oder Industrie-Aktie fuer die Ueberlagerung mit SMARD-Spotpreisen
                  </p>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {stockImpact.items.map((it) => (
                    <button
                      key={it.ticker}
                      onClick={() => setSelectedTicker(it.ticker)}
                      className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                        selectedTicker === it.ticker
                          ? "bg-indigo-600 text-white"
                          : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                      }`}
                    >
                      {it.ticker} ({it.company_name.split(" ")[0]})
                    </button>
                  ))}
                </div>
              </div>

              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={stockSeries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="trade_date" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={20} />
                    <YAxis yAxisId="left" domain={["auto", "auto"]} tick={{ fill: "#818cf8", fontSize: 10 }} />
                    <YAxis yAxisId="right" orientation="right" tick={{ fill: "#f59e0b", fontSize: 10 }} />
                    <Tooltip
                      contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", fontSize: 12 }}
                    />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Line
                      yAxisId="left"
                      type="monotone"
                      dataKey="close_price"
                      name={`${selectedTicker} Schlusskurs (EUR)`}
                      stroke="#818cf8"
                      strokeWidth={2.2}
                      dot={false}
                    />
                    <Area
                      yAxisId="right"
                      type="monotone"
                      dataKey="avg_price_eur_mwh"
                      name="Ø Strompreis (EUR/MWh)"
                      stroke="#f59e0b"
                      fill="#f59e0b"
                      fillOpacity={0.14}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
              <h3 className="mb-3 text-sm font-semibold text-white">
                Statistische Event-Study: Reaktion nach Strompreis-Spitzen & Dunkelflauten
              </h3>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-800 text-slate-400">
                    <tr>
                      <th className="py-2 pr-3">Aktie</th>
                      <th className="py-2 pr-3">Rolle im Energiesystem</th>
                      <th className="py-2 pr-3">Kurs</th>
                      <th className="py-2 pr-3">Korr. Preis</th>
                      <th className="py-2 pr-3">Ø T+1 nach Spitze</th>
                      <th className="py-2 pr-3">Ø T+3 nach Spitze</th>
                      <th className="py-2 pr-3">Ø T+1 Dunkelflaute</th>
                      <th className="py-2">Signal</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {stockImpact.items.map((s) => (
                      <tr key={s.ticker}>
                        <td className="py-2.5 pr-3 font-semibold text-white">
                          {s.company_name} <span className="text-slate-400">({s.ticker})</span>
                        </td>
                        <td className="py-2.5 pr-3 text-slate-300">{s.sector_role}</td>
                        <td className="py-2.5 pr-3 font-mono text-white">{s.latest_close.toFixed(2)} €</td>
                        <td className="py-2.5 pr-3 font-mono text-slate-300">
                          {s.corr_with_price ?? "–"}
                        </td>
                        <td className="py-2.5 pr-3 font-mono">
                          {s.avg_return_1d_after_price_spike != null ? `${s.avg_return_1d_after_price_spike} %` : "–"}
                        </td>
                        <td className="py-2.5 pr-3 font-mono">
                          {s.avg_return_3d_after_price_spike != null ? `${s.avg_return_3d_after_price_spike} %` : "–"}
                        </td>
                        <td className="py-2.5 pr-3 font-mono">
                          {s.avg_return_1d_after_dunkelflaute != null ? `${s.avg_return_1d_after_dunkelflaute} %` : "–"}
                        </td>
                        <td className="py-2.5">
                          <span
                            className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                              s.signal_strength === "auffaellig"
                                ? "bg-emerald-500/20 text-emerald-300"
                                : s.signal_strength === "moderat"
                                  ? "bg-amber-500/20 text-amber-300"
                                  : "bg-slate-800 text-slate-400"
                            }`}
                          >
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
        )}

        {/* TAB 3: KI-ANALYSE-AGENT MIT LIVE TOOL-TRACE */}
        {tab === "agent" && (
          <div className="space-y-6">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
              <h2 className="text-sm font-semibold text-white">
                KI-Analyse-Agent (Read-Only SQL-Tools + Structured Output + Kosten/Latenz)
              </h2>
              <p className="mt-1 text-xs text-slate-400">
                Der Agent erfindet keine Zahlen: Er ruft zuerst 4 geprüfte Read-Only-Tools auf und zeigt jeden Schritt rechts im Trace.
              </p>

              <div className="mt-3 flex flex-wrap gap-2">
                {PRESET_QUESTIONS.map((pq, i) => (
                  <button
                    key={i}
                    onClick={() => {
                      setAgentQuestion(pq);
                      void handleRunAgent(pq);
                    }}
                    className="rounded-lg border border-slate-700 bg-slate-800/70 px-3 py-1.5 text-left text-xs text-slate-300 hover:border-emerald-500/50 hover:text-white"
                  >
                    Beispiel {i + 1}: {pq.slice(0, 68)}...
                  </button>
                ))}
              </div>

              <div className="mt-4 flex flex-col gap-3 sm:flex-row">
                <input
                  value={agentQuestion}
                  onChange={(e) => setAgentQuestion(e.target.value)}
                  className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-white focus:border-emerald-500 focus:outline-none"
                  placeholder="Frage an den Energie- & Aktien-Agenten..."
                />
                <button
                  onClick={() => void handleRunAgent()}
                  disabled={agentLoading}
                  className="inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-600 px-5 py-2 text-sm font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
                >
                  <Bot className="h-4 w-4" />
                  {agentLoading ? "Agent analysiert..." : "Agent ausfuehren"}
                </button>
              </div>
            </div>

            {agentReport && (
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
                {/* Left 2 cols: Grounded Report + Stock Impact Guesses */}
                <div className="space-y-4 lg:col-span-2">
                  <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
                    <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                      <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-medium text-emerald-300">
                        Modus: {agentReport.mode}
                      </span>
                      <span className="font-mono text-xs text-slate-400">
                        Latenz: {agentReport.latency_ms} ms · Kosten: ${agentReport.estimated_cost_usd.toFixed(4)}
                      </span>
                    </div>
                    <p className="text-sm leading-relaxed text-slate-100">{agentReport.summary}</p>
                    <ul className="mt-4 space-y-1.5 text-xs text-slate-300">
                      {agentReport.key_findings.map((kf, idx) => (
                        <li key={idx} className="flex gap-2">
                          <span className="text-emerald-400">•</span>
                          <span>{kf}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
                    <h3 className="mb-3 text-sm font-semibold text-white">
                      Strukturierter Aktien-Impact-Guess (Daten-basiert, ehrlich kalibriert)
                    </h3>
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      {agentReport.stock_impact_guesses.map((g) => (
                        <div key={g.ticker} className="rounded-lg border border-slate-800 bg-slate-950/70 p-3.5">
                          <div className="flex items-center justify-between">
                            <span className="text-xs font-bold text-white">
                              {g.company_name} ({g.ticker})
                            </span>
                            <span
                              className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                                g.direction === "leicht positiv"
                                  ? "bg-emerald-500/20 text-emerald-300"
                                  : g.direction === "leicht negativ"
                                    ? "bg-rose-500/20 text-rose-300"
                                    : "bg-slate-800 text-slate-300"
                              }`}
                            >
                              {g.direction} · Konfidenz: {g.confidence}
                            </span>
                          </div>
                          <p className="mt-2 text-xs leading-relaxed text-slate-400">{g.rationale}</p>
                        </div>
                      ))}
                    </div>
                    <p className="mt-3 text-[11px] text-slate-500">{agentReport.disclaimer}</p>
                  </div>
                </div>

                {/* Right col: X-Ray Tool Trace */}
                <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
                  <h3 className="mb-3 text-sm font-semibold text-white">Agent Tool-Trace (Roentgenblick)</h3>
                  <div className="space-y-3">
                    {agentReport.tool_trace.map((step) => (
                      <div key={step.step} className="rounded-lg border border-slate-800 bg-slate-950 p-3 text-xs">
                        <div className="flex items-center justify-between">
                          <span className="font-mono font-semibold text-emerald-400">
                            #{step.step} {step.tool_name}()
                          </span>
                          <span className="font-mono text-[11px] text-slate-400">{step.duration_ms} ms</span>
                        </div>
                        <div className="mt-1 font-mono text-[11px] text-slate-500">
                          args: {JSON.stringify(step.arguments)}
                        </div>
                        <div className="mt-1.5 break-all rounded bg-slate-900 p-2 font-mono text-[10px] text-slate-300">
                          {step.result_summary}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 4: ANOMALIE-EXPLORER */}
        {tab === "anomalies" && (
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h2 className="mb-3 text-sm font-semibold text-white">
              Automatisch erkannte Netz- & Preis-Anomalien (SMARD)
            </h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">Zeitpunkt (UTC)</th>
                    <th className="py-2 pr-3">Typ</th>
                    <th className="py-2 pr-3">Schwere</th>
                    <th className="py-2 pr-3">Wert</th>
                    <th className="py-2">Erklaerung</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {anomalies.map((a, idx) => (
                    <tr key={`${a.ts_utc}-${a.event_type}-${idx}`}>
                      <td className="py-2.5 pr-3 font-mono text-slate-300">{fmtShortDate(a.ts_utc)}</td>
                      <td className="py-2.5 pr-3 font-semibold text-white">{a.event_type}</td>
                      <td className="py-2.5 pr-3">
                        <span
                          className={`rounded-full px-2 py-0.5 text-[11px] ${
                            a.severity === "hoch"
                              ? "bg-rose-500/20 text-rose-300"
                              : "bg-amber-500/20 text-amber-300"
                          }`}
                        >
                          {a.severity}
                        </span>
                      </td>
                      <td className="py-2.5 pr-3 font-mono text-slate-200">{a.metric_value}</td>
                      <td className="py-2.5 text-slate-400">{a.description}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* TAB 5: CSV-DEMO & ARCHITEKTUR */}
        {tab === "csv" && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
              <h2 className="text-sm font-semibold text-white">Eigene Zeitreihen-CSV live testen</h2>
              <p className="mt-1 text-xs text-slate-400">
                Lade eine CSV mit numerischer Spalte (z. B. <code>load_mwh</code> oder <code>value</code>) hoch – das Backend vergleicht sofort Naive Lag-1 vs. Ridge Regression.
              </p>

              <div className="mt-4 flex flex-wrap items-center gap-3">
                <label className="cursor-pointer rounded-lg border border-slate-700 bg-slate-800 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-700">
                  CSV-Datei auswaehlen
                  <input
                    type="file"
                    accept=".csv"
                    className="hidden"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) {
                        void api.analyzeCsv(f).then(setCsvResult).catch((err) => setError(String(err)));
                      }
                    }}
                  />
                </label>
                <button
                  onClick={() => void handleSampleCsv()}
                  className="rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-500"
                >
                  1-Klick Beispiel-CSV testen
                </button>
              </div>

              {csvResult && (
                <div className="mt-4 space-y-3 rounded-lg border border-slate-800 bg-slate-950 p-4 text-xs">
                  <div className="font-semibold text-emerald-400">
                    {csvResult.filename} ({csvResult.rows_parsed} Zeilen)
                  </div>
                  <div className="grid grid-cols-3 gap-2 font-mono">
                    <div>
                      <div className="text-slate-500">Baseline MAE</div>
                      <div className="text-white">{csvResult.mae_baseline}</div>
                    </div>
                    <div>
                      <div className="text-slate-500">ML Ridge MAE</div>
                      <div className="text-emerald-400">{csvResult.mae_ml_model}</div>
                    </div>
                    <div>
                      <div className="text-slate-500">Verbesserung</div>
                      <div className="text-sky-400">{csvResult.improvement_pct} %</div>
                    </div>
                  </div>
                  <div className="text-slate-400">{csvResult.note}</div>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
              <h2 className="text-sm font-semibold text-white">Architektur-Entscheidungen (ADRs im Repo)</h2>
              <ul className="mt-3 space-y-2.5 text-xs text-slate-300">
                <li>
                  <strong className="text-white">ADR-001 PostgreSQL statt CSV:</strong> Idempotente UPSERTs, Indizes und SQL-Views fuer Energie-Aktien-Joins.
                </li>
                <li>
                  <strong className="text-white">ADR-002 ML + Tool-Agent trennen:</strong> Deterministische Zahlen per scikit-learn/SQL; KI-Agent ruft nur Read-Only-Tools auf und halluziniert keine Metriken.
                </li>
                <li>
                  <strong className="text-white">ADR-003 FastAPI + Pydantic v2:</strong> Strikte Vertragssicherheit & automatische OpenAPI/Swagger-Doku.
                </li>
                <li>
                  <strong className="text-white">ADR-004 Docker Compose:</strong> 3 isolierte Container (DB, Backend, Frontend) mit Healthchecks — 1 Befehl zum Starten.
                </li>
                <li>
                  <strong className="text-white">ADR-005 Ehrlicher Aktien-Backtest:</strong> Klare Trennung zwischen gut vorhersagbarer Stromlast und stark verrauschten Aktienkursen.
                </li>
                <li>
                  <strong className="text-white">ADR-006 PyTorch, Prometheus, K8s &amp; Playwright:</strong> Neuronales Netz im Benchmark, Live-<code>/metrics</code>-Scrape, Kubernetes-Manifeste &amp; automatische Browser-E2E-Tests.
                </li>
              </ul>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

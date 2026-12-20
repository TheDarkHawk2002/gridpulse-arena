import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  BatteryCharging,
  Bot,
  CloudSun,
  RefreshCw,
  Sparkles,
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
  ReferenceLine,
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
  type BessSimulationResponse,
  type CsvAnalysisResponse,
  type HealthResponse,
  type OpsStatusResponse,
  type StockImpactResponse,
  type StockSeriesPoint,
  type WeatherAblationResponse,
} from "./api";

type TabId = "arena" | "trading" | "stocks" | "agent" | "anomalies" | "csv";

const PRESET_QUESTIONS = [
  "Aktuelle Strompreis-Anomalien, ML-Vergleich & Aktien-Einschaetzung",
  "Wie reagieren RWE & BASF historisch auf Preisspitzen?",
  "Wo gewinnt unser Ensemble gegen die SMARD-Prognose?",
];

function fmtTime(iso: string) {
  return new Intl.DateTimeFormat("de-DE", {
    timeZone: "Europe/Berlin",
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso));
}

function toGw(mwh: number | null | undefined): number | null {
  return mwh == null ? null : Math.round((mwh / 1000) * 100) / 100;
}

export default function App() {
  const [tab, setTab] = useState<TabId>("arena");
  const [hours, setHours] = useState<number>(96);
  const [showAllModels, setShowAllModels] = useState<boolean>(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [arena, setArena] = useState<ArenaCompareResponse | null>(null);
  const [anomalies, setAnomalies] = useState<AnomalyItem[]>([]);
  const [stockImpact, setStockImpact] = useState<StockImpactResponse | null>(null);
  const [selectedTicker, setSelectedTicker] = useState<string>("RWE.DE");
  const [stockSeries, setStockSeries] = useState<StockSeriesPoint[]>([]);
  const [agentQuestion, setAgentQuestion] = useState<string>(PRESET_QUESTIONS[0]);
  const [agentReport, setAgentReport] = useState<AgentReport | null>(null);
  const [csvResult, setCsvResult] = useState<CsvAnalysisResponse | null>(null);
  const [bessCap, setBessCap] = useState<number>(20);
  const [bessFee, setBessFee] = useState<number>(2);
  const [bess, setBess] = useState<BessSimulationResponse | null>(null);
  const [weather, setWeather] = useState<WeatherAblationResponse | null>(null);
  const [ops, setOps] = useState<OpsStatusResponse | null>(null);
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
        api.anomalies(40),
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

  useEffect(() => {
    void api
      .tradingBess(bessCap, bessFee)
      .then(setBess)
      .catch(() => setBess(null));
  }, [bessCap, bessFee, health?.energy_rows]);

  useEffect(() => {
    void api
      .weatherAblation()
      .then(setWeather)
      .catch(() => setWeather(null));
    void api
      .opsStatus()
      .then(setOps)
      .catch(() => setOps(null));
  }, [health?.energy_rows, agentReport?.generated_at]);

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

  // Merge historical points + 24h future forecast into one seamless GW timeline
  const histPoints =
    arena?.points.map((p) => ({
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
    })) ?? [];

  const splitLabel = histPoints.length > 0 ? histPoints[histPoints.length - 1].label : undefined;

  const futurePoints =
    arena?.future_24h.map((f) => ({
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
    })) ?? [];

  // Connect the last historical point smoothly to the future line
  if (histPoints.length > 0 && futurePoints.length > 0) {
    const lastHist = histPoints[histPoints.length - 1];
    lastHist.future_gw = lastHist.load_gw;
  }

  const combinedChart = [...histPoints, ...futurePoints];
  const topScore = arena?.scorecards[0];
  const kp = arena?.key_predictions;

  return (
    <div className="min-h-screen bg-[#070b14] text-slate-100">
      {/* Compact Header */}
      <header className="sticky top-0 z-20 border-b border-slate-800/80 bg-[#070b14]/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-6 py-3.5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/30">
              <Zap className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-white">GridPulse Arena</h1>
              <p className="text-[11px] text-slate-400">Stromnetz-Prognose · Aktien-Check · KI-Agent</p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <a
              href={`${api.baseUrl}/metrics`}
              target="_blank"
              rel="noreferrer"
              className="rounded-lg border border-slate-800 bg-slate-900 px-2.5 py-1.5 text-[11px] font-medium text-slate-400 hover:border-slate-700 hover:text-slate-200"
            >
              /metrics
            </a>
            <a
              href={`${api.baseUrl}/docs`}
              target="_blank"
              rel="noreferrer"
              className="rounded-lg border border-slate-800 bg-slate-900 px-2.5 py-1.5 text-[11px] font-medium text-slate-400 hover:border-slate-700 hover:text-slate-200"
            >
              API Docs
            </a>
            <button
              onClick={handleSync}
              disabled={syncing}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} />
              {syncing ? "Sync..." : "Live-Sync"}
            </button>
          </div>
        </div>

        <nav className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-6 pb-2.5">
          {(
            [
              ["arena", "Prognose & 24h-Ausblick", Activity],
              ["trading", "Trading Desk (BESS)", BatteryCharging],
              ["stocks", "Aktien-Impact", TrendingUp],
              ["agent", "KI-Agent", Bot],
              ["anomalies", `Anomalien (${anomalies.length})`, AlertTriangle],
              ["csv", "Betrieb & CSV", Upload],
            ] as const
          ).map(([id, label, Icon]) => (
            <button
              key={id}
              onClick={() => {
                setTab(id);
                setError(null);
              }}
              className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-1.5 text-xs font-medium transition ${
                tab === id
                  ? "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/40"
                  : "text-slate-400 hover:bg-slate-900 hover:text-slate-200"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </button>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 px-6 py-6">
        {error && (
          <div className="rounded-xl border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        {/* HERO KEY METRICS & KEY PREDICTIONS */}
        <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {/* Card 1: 24h Peak Prediction */}
          <div className="relative overflow-hidden rounded-2xl border border-emerald-500/30 bg-gradient-to-br from-emerald-950/40 via-slate-900 to-slate-900 p-5">
            <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-emerald-400">
              <span>24h Peak-Prognose</span>
              <Sparkles className="h-4 w-4" />
            </div>
            <div className="mt-2 flex items-baseline gap-2">
              <span className="text-3xl font-bold tracking-tight text-white">
                {kp ? `${kp.next_peak_gw.toFixed(1)} GW` : "–"}
              </span>
              <span className="text-xs text-slate-400">{kp ? fmtTime(kp.next_peak_ts_utc) : ""}</span>
            </div>
            <div className="mt-2 flex items-center justify-between text-xs">
              <span className="text-slate-400">Tief: {kp ? `${kp.next_low_gw.toFixed(1)} GW` : "–"}</span>
              {kp && (
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                    kp.grid_status === "Preisspitzen-Risiko"
                      ? "bg-amber-500/20 text-amber-300"
                      : kp.grid_status === "Erhoehte Last"
                        ? "bg-sky-500/20 text-sky-300"
                        : "bg-emerald-500/20 text-emerald-300"
                  }`}
                >
                  {kp.grid_status}
                </span>
              )}
            </div>
          </div>

          {/* Card 2: Best Model Accuracy */}
          <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
            <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
              <span>Bestes Modell</span>
              <Activity className="h-4 w-4 text-purple-400" />
            </div>
            <div className="mt-2 flex items-baseline gap-2">
              <span className="text-3xl font-bold tracking-tight text-white">
                {topScore ? `${topScore.mape_pct} %` : "–"}
              </span>
              <span className="text-xs text-emerald-400">Fehler (MAPE)</span>
            </div>
            <div className="mt-2 flex items-center justify-between text-xs">
              <span className="truncate text-slate-300">{topScore ? topScore.label : "–"}</span>
              <span className="ml-2 shrink-0 font-mono text-purple-300">
                {topScore ? `R² ${topScore.r2_score}` : ""}
              </span>
            </div>
          </div>

          {/* Card 3: Live Price & Renewables */}
          <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
            <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
              <span>Strompreis &amp; Grünstrom</span>
              <Zap className="h-4 w-4 text-amber-400" />
            </div>
            <div className="mt-2 flex items-baseline gap-2">
              <span className="text-3xl font-bold tracking-tight text-white">
                {kp?.latest_price_eur_mwh != null ? `${kp.latest_price_eur_mwh.toFixed(0)} €` : "–"}
              </span>
              <span className="text-xs text-slate-400">/ MWh</span>
            </div>
            <div className="mt-2 flex items-center justify-between text-xs text-slate-400">
              <span>Erneuerbare: {kp?.latest_renewables_pct != null ? `${kp.latest_renewables_pct} %` : "–"}</span>
              <span>{health ? `${health.energy_rows} Std. DB` : ""}</span>
            </div>
          </div>

          {/* Card 4: Honest Stock Signal */}
          <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
            <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
              <span>Aktien-Backtest</span>
              <TrendingUp className="h-4 w-4 text-indigo-400" />
            </div>
            <div className="mt-2 flex items-baseline gap-2">
              <span className="text-3xl font-bold tracking-tight text-white">
                {stockImpact?.backtest_hit_rate_pct != null ? `${stockImpact.backtest_hit_rate_pct} %` : "–"}
              </span>
              <span className="text-xs text-slate-400">Trefferquote</span>
            </div>
            <div className="mt-2 flex items-center justify-between text-xs">
              <span className="text-slate-400">5 DE-Aktien</span>
              <span className="rounded-full bg-slate-800 px-2 py-0.5 text-[10px] text-slate-300">
                Rauschen dominiert
              </span>
            </div>
          </div>
        </section>

        {loading && !arena && (
          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-12 text-center text-sm text-slate-400">
            Lade Live-Daten...
          </div>
        )}

        {/* TAB 1: PROGNOSE-ARENA & 24H-VORHERSAGE */}
        {tab === "arena" && arena && (
          <div className="space-y-6">
            <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
              <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-semibold text-white">
                    Stromverbrauch (GW): Ist vs. SMARD vs. +24h KI-Vorhersage
                  </h2>
                  <p className="text-xs text-slate-400">
                    Links: Backtest · Rechts von „JETZT“: 24h-Prognose mit 90%-Korridor
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    onClick={() => setShowAllModels((v) => !v)}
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
                        onClick={() => setHours(h)}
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
                    <YAxis
                      tick={{ fill: "#94a3b8", fontSize: 11 }}
                      domain={["auto", "auto"]}
                      unit=" GW"
                      width={58}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0b1220",
                        borderColor: "#334155",
                        borderRadius: "10px",
                        fontSize: 12,
                      }}
                    />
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

            {/* Clean Scorecards + Price/Renewables */}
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
                          <td className="py-2.5 pr-2 font-mono text-slate-300">
                            {(c.mae_mwh / 1000).toFixed(2)} GW
                          </td>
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
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#0b1220",
                          borderColor: "#334155",
                          borderRadius: "10px",
                          fontSize: 12,
                        }}
                      />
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
        )}

        {/* TAB 2: TRADING DESK (BESS P&L + WETTER-ABLATION) */}
        {tab === "trading" && bess && (
          <div className="space-y-6">
            {/* BESS Key Quant Metrics */}
            {bess.scorecards[0] && (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-2xl border border-emerald-500/30 bg-emerald-950/20 p-5">
                  <div className="text-[11px] font-medium uppercase tracking-wider text-emerald-400">
                    ML-Bot P&amp;L ({bess.days_simulated} Tage)
                  </div>
                  <div className="mt-2 text-3xl font-bold text-white">
                    {bess.scorecards[0].total_pnl_eur.toLocaleString("de-DE")} €
                  </div>
                  <div className="mt-1 text-xs text-slate-400">
                    {bess.power_mw} MW / {bess.capacity_mwh} MWh · {bess.efficiency_pct}% Wirkungsgrad
                  </div>
                </div>
                <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
                  <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                    Capture Rate (vs. Optimum)
                  </div>
                  <div className="mt-2 text-3xl font-bold text-emerald-300">
                    {bess.scorecards[0].capture_rate_pct} %
                  </div>
                  <div className="mt-1 text-xs text-slate-400">
                    Gewinntage: {bess.scorecards[0].win_days_pct} %
                  </div>
                </div>
                <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
                  <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                    Sharpe Ratio (ann.)
                  </div>
                  <div className="mt-2 text-3xl font-bold text-white">{bess.scorecards[0].sharpe_ratio}</div>
                  <div className="mt-1 text-xs text-slate-400">Zyklen: {bess.scorecards[0].cycles_used}</div>
                </div>
                <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
                  <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                    Max Drawdown
                  </div>
                  <div className="mt-2 text-3xl font-bold text-amber-300">
                    -{bess.scorecards[0].max_drawdown_eur.toLocaleString("de-DE")} €
                  </div>
                  <div className="mt-1 text-xs text-slate-400">
                    Gebühr: {bess.fee_eur_mwh} € · Degradation: {bess.degradation_eur_mwh} €/MWh
                  </div>
                </div>
              </div>
            )}

            {/* Cumulative P&L Chart + Controls */}
            <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-semibold text-white">
                    Batteriespeicher-Arbitrage: Kumulierte P&amp;L (€)
                  </h2>
                  <p className="text-xs text-slate-400">
                    Expanding Walk-Forward · SoC 10–90 % · inkl. {bess.degradation_eur_mwh} €/MWh LFP-Degradation
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-3 text-xs">
                  <div className="flex items-center gap-1 rounded-lg bg-slate-950 p-1 ring-1 ring-slate-800">
                    <span className="px-1.5 text-slate-400">Speicher:</span>
                    {[10, 20, 40].map((c) => (
                      <button
                        key={c}
                        onClick={() => setBessCap(c)}
                        className={`rounded px-2 py-0.5 font-medium ${
                          bessCap === c ? "bg-emerald-600 text-white" : "text-slate-400 hover:text-white"
                        }`}
                      >
                        {c} MWh
                      </button>
                    ))}
                  </div>
                  <div className="flex items-center gap-1 rounded-lg bg-slate-950 p-1 ring-1 ring-slate-800">
                    <span className="px-1.5 text-slate-400">Gebühr:</span>
                    {[0, 2, 5].map((f) => (
                      <button
                        key={f}
                        onClick={() => setBessFee(f)}
                        className={`rounded px-2 py-0.5 font-medium ${
                          bessFee === f ? "bg-indigo-600 text-white" : "text-slate-400 hover:text-white"
                        }`}
                      >
                        {f} €
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={bess.daily_pnl}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                    <XAxis dataKey="trade_date" tick={{ fill: "#94a3b8", fontSize: 11 }} minTickGap={16} />
                    <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} unit=" €" width={68} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0b1220",
                        borderColor: "#334155",
                        borderRadius: "10px",
                        fontSize: 12,
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Line
                      type="monotone"
                      dataKey="perfect_cum_eur"
                      name="Perfect Foresight (Optimum)"
                      stroke="#94a3b8"
                      strokeWidth={1.8}
                      strokeDasharray="5 4"
                      dot={false}
                      isAnimationActive={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="ml_bot_cum_eur"
                      name="ML-Prognose-Bot (€)"
                      stroke="#10b981"
                      strokeWidth={2.8}
                      dot={false}
                      isAnimationActive={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="rule_bot_cum_eur"
                      name="Fester Zeitplan-Bot (€)"
                      stroke="#f59e0b"
                      strokeWidth={2}
                      dot={false}
                      isAnimationActive={false}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Strategy Table + Open-Meteo Weather Ablation */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
                <h3 className="mb-3 text-sm font-semibold text-white">Strategie-Scorecards</h3>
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
        )}

        {/* TAB 3: AKTIEN-IMPACT */}
        {tab === "stocks" && stockImpact && (
          <div className="space-y-6">
            <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-semibold text-white">
                    {selectedTicker} Kurs vs. deutscher Strompreis
                  </h2>
                  <p className="text-xs text-slate-400">
                    Backtest-Trefferquote: <strong className="text-white">{stockImpact.backtest_hit_rate_pct} %</strong> ·
                    Ehrliches Ergebnis: kurzfristig dominiert Marktrauschen (keine Anlageberatung)
                  </p>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {stockImpact.items.map((it) => (
                    <button
                      key={it.ticker}
                      onClick={() => setSelectedTicker(it.ticker)}
                      className={`rounded-lg px-2.5 py-1 text-xs font-medium ${
                        selectedTicker === it.ticker
                          ? "bg-indigo-600 text-white"
                          : "bg-slate-800 text-slate-300 hover:bg-slate-700"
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
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0b1220",
                        borderColor: "#334155",
                        borderRadius: "10px",
                        fontSize: 12,
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Line
                      yAxisId="left"
                      type="monotone"
                      dataKey="close_price"
                      name={`${selectedTicker} (€)`}
                      stroke="#818cf8"
                      strokeWidth={2.5}
                      dot={false}
                      isAnimationActive={false}
                    />
                    <Area
                      yAxisId="right"
                      type="monotone"
                      dataKey="avg_price_eur_mwh"
                      name="Ø Strompreis (€/MWh)"
                      stroke="#f59e0b"
                      fill="#f59e0b"
                      fillOpacity={0.14}
                      isAnimationActive={false}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
              <h3 className="mb-3 text-sm font-semibold text-white">Event-Study nach Preisspitzen &amp; Dunkelflauten</h3>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-800 text-[11px] text-slate-400">
                    <tr>
                      <th className="py-2 pr-3">Aktie</th>
                      <th className="py-2 pr-3">Kurs</th>
                      <th className="py-2 pr-3">Korr. Preis</th>
                      <th className="py-2 pr-3">Ø T+1 Spitze</th>
                      <th className="py-2 pr-3">Ø T+3 Spitze</th>
                      <th className="py-2">Signal</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {stockImpact.items.map((s) => (
                      <tr key={s.ticker}>
                        <td className="py-2.5 pr-3 font-semibold text-white">
                          {s.company_name} <span className="font-normal text-slate-500">({s.ticker})</span>
                        </td>
                        <td className="py-2.5 pr-3 font-mono text-white">{s.latest_close.toFixed(2)} €</td>
                        <td className="py-2.5 pr-3 font-mono text-slate-300">{s.corr_with_price ?? "–"}</td>
                        <td className="py-2.5 pr-3 font-mono">
                          {s.avg_return_1d_after_price_spike != null ? `${s.avg_return_1d_after_price_spike} %` : "–"}
                        </td>
                        <td className="py-2.5 pr-3 font-mono">
                          {s.avg_return_3d_after_price_spike != null ? `${s.avg_return_3d_after_price_spike} %` : "–"}
                        </td>
                        <td className="py-2.5">
                          <span className="rounded-full bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300">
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

        {/* TAB 3: KI-AGENT */}
        {tab === "agent" && (
          <div className="space-y-6">
            <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
              <div className="flex flex-wrap gap-2">
                {PRESET_QUESTIONS.map((pq, i) => (
                  <button
                    key={i}
                    onClick={() => {
                      setAgentQuestion(pq);
                      void handleRunAgent(pq);
                    }}
                    className="rounded-lg border border-slate-800 bg-slate-950 px-3 py-1.5 text-xs text-slate-300 hover:border-emerald-500/50 hover:text-white"
                  >
                    {pq}
                  </button>
                ))}
              </div>

              <div className="mt-3 flex flex-col gap-2.5 sm:flex-row">
                <input
                  value={agentQuestion}
                  onChange={(e) => setAgentQuestion(e.target.value)}
                  className="flex-1 rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-2 text-sm text-white focus:border-emerald-500 focus:outline-none"
                />
                <button
                  onClick={() => void handleRunAgent()}
                  disabled={agentLoading}
                  className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 px-5 py-2 text-sm font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
                >
                  <Bot className="h-4 w-4" />
                  {agentLoading ? "Analysiert..." : "Agent starten"}
                </button>
              </div>
            </div>

            {agentReport && (
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
                <div className="space-y-4 lg:col-span-2">
                  <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
                    <div className="mb-3 flex items-center justify-between text-xs">
                      <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 font-medium text-emerald-300">
                        {agentReport.mode}
                      </span>
                      <span className="font-mono text-slate-400">
                        {agentReport.latency_ms} ms · ${agentReport.estimated_cost_usd.toFixed(4)}
                      </span>
                    </div>
                    <p className="text-sm leading-relaxed text-white">{agentReport.summary}</p>
                    <ul className="mt-3 space-y-1 text-xs text-slate-300">
                      {agentReport.key_findings.map((kf, idx) => (
                        <li key={idx} className="flex gap-2">
                          <ArrowUpRight className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                          <span>{kf}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    {agentReport.stock_impact_guesses.map((g) => (
                      <div key={g.ticker} className="rounded-xl border border-slate-800 bg-slate-900/70 p-3.5">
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
                            {g.direction} ({g.confidence})
                          </span>
                        </div>
                        <p className="mt-1.5 text-[11px] leading-relaxed text-slate-400">{g.rationale}</p>
                      </div>
                    ))}
                  </div>
                  <p className="text-[11px] text-slate-500">{agentReport.disclaimer}</p>
                </div>

                <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
                  <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Read-Only Tool-Trace
                  </h3>
                  <div className="space-y-2.5">
                    {agentReport.tool_trace.map((step) => (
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
        )}

        {/* TAB 4: ANOMALIEN */}
        {tab === "anomalies" && (
          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
            <h2 className="mb-3 text-sm font-semibold text-white">Erkannte Netz-Anomalien</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-[11px] text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">Zeit (UTC)</th>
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
        )}

        {/* TAB 5: BETRIEB, DATA-QUALITY, AUDIT-LOG & CSV */}
        {tab === "csv" && (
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
                      if (f) {
                        void api.analyzeCsv(f).then(setCsvResult).catch((err) => setError(String(err)));
                      }
                    }}
                  />
                </label>
                <button
                  onClick={() => void handleSampleCsv()}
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
              <h2 className="text-sm font-semibold text-white">Architektur (6 ADRs)</h2>
              <div className="mt-3 grid grid-cols-1 gap-2 text-xs text-slate-300">
                <div className="rounded-lg bg-slate-950 px-3 py-2">
                  <strong className="text-white">ADR-001:</strong> PostgreSQL 16 + SQL-Views statt CSV
                </div>
                <div className="rounded-lg bg-slate-950 px-3 py-2">
                  <strong className="text-white">ADR-002:</strong> Deterministisches ML + Read-Only KI-Agent
                </div>
                <div className="rounded-lg bg-slate-950 px-3 py-2">
                  <strong className="text-white">ADR-003:</strong> FastAPI + Pydantic v2 + Swagger
                </div>
                <div className="rounded-lg bg-slate-950 px-3 py-2">
                  <strong className="text-white">ADR-004:</strong> Docker Compose mit Healthchecks
                </div>
                <div className="rounded-lg bg-slate-950 px-3 py-2">
                  <strong className="text-white">ADR-005:</strong> Ehrliche Aktien-Event-Study statt Hype
                </div>
                <div className="rounded-lg bg-slate-950 px-3 py-2">
                  <strong className="text-white">ADR-006:</strong> PyTorch, Prometheus, K8s &amp; Playwright E2E
                </div>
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
        )}
      </main>
    </div>
  );
}

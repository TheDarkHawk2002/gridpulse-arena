import { useEffect, useState } from "react";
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
import { AgentTab } from "./components/AgentTab";
import { AnomaliesTab } from "./components/AnomaliesTab";
import { ArenaTab } from "./components/ArenaTab";
import { EnergyBackdrop } from "./components/EnergyBackdrop";
import { Header } from "./components/Header";
import { HeroKpis } from "./components/HeroKpis";
import { OpsCsvTab } from "./components/OpsCsvTab";
import { StocksTab } from "./components/StocksTab";
import { TradingDeskTab } from "./components/TradingDeskTab";
import { PRESET_QUESTIONS, type TabId } from "./utils/format";

const VALID_TABS: TabId[] = ["arena", "trading", "stocks", "agent", "anomalies", "csv"];

function readInitialTab(): TabId {
  const hash = window.location.hash.replace(/^#/, "") as TabId;
  return VALID_TABS.includes(hash) ? hash : "arena";
}

function TabSkeleton({ label }: { label: string }) {
  return (
    <div className="animate-pulse rounded-2xl border border-slate-800 bg-slate-900/70 p-10 text-center text-xs text-slate-400">
      {label}
    </div>
  );
}

export default function App() {
  const [tab, setTab] = useState<TabId>(readInitialTab);
  const [hours, setHours] = useState<number>(96);
  const [showAllModels, setShowAllModels] = useState<boolean>(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [arena, setArena] = useState<ArenaCompareResponse | null>(null);
  const [anomalies, setAnomalies] = useState<AnomalyItem[]>([]);
  const [stockImpact, setStockImpact] = useState<StockImpactResponse | null>(null);
  const [selectedTicker, setSelectedTicker] = useState<string>("RWE.DE");
  const [stockSeries, setStockSeries] = useState<StockSeriesPoint[]>([]);
  const [agentQuestion, setAgentQuestion] = useState<string>(PRESET_QUESTIONS[0].query);
  const [agentReport, setAgentReport] = useState<AgentReport | null>(null);
  const [csvResult, setCsvResult] = useState<CsvAnalysisResponse | null>(null);
  const [bessCap, setBessCap] = useState<number>(20);
  const [bessFee, setBessFee] = useState<number>(2);
  const [bessDeg, setBessDeg] = useState<number>(8);
  const [bessCycles, setBessCycles] = useState<number>(1.5);
  const [bess, setBess] = useState<BessSimulationResponse | null>(null);
  const [bessLoading, setBessLoading] = useState<boolean>(false);
  const [weather, setWeather] = useState<WeatherAblationResponse | null>(null);
  const [ops, setOps] = useState<OpsStatusResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [syncing, setSyncing] = useState<boolean>(false);
  const [agentLoading, setAgentLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  function selectTab(nextTab: TabId) {
    setTab(nextTab);
    setError(null);
    if (window.location.hash !== `#${nextTab}`) {
      window.history.replaceState(null, "", `#${nextTab}`);
    }
  }

  useEffect(() => {
    const onHashChange = () => setTab(readInitialTab());
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  async function loadAll(selectedHours = hours) {
    setLoading(true);
    setError(null);
    const results = await Promise.allSettled([
      api.health().then((h) => setHealth(h)),
      api.arenaCompare(selectedHours).then((a) => setArena(a)),
      api.anomalies(60).then((an) => setAnomalies(an)),
      api.stocksImpact().then((st) => setStockImpact(st)),
    ]);
    const rejected = results.find((r): r is PromiseRejectedResult => r.status === "rejected");
    if (rejected) {
      setError(rejected.reason instanceof Error ? rejected.reason.message : "Backend nicht erreichbar");
    }
    setLoading(false);
  }

  useEffect(() => {
    void loadAll(96);
  }, []);

  useEffect(() => {
    if (!arena) return;
    void api
      .arenaCompare(hours)
      .then(setArena)
      .catch((e) => setError(e instanceof Error ? e.message : "Prognose-Daten fehlgeschlagen"));
  }, [hours]);

  useEffect(() => {
    void api.stocksSeries(selectedTicker).then(setStockSeries).catch(() => setStockSeries([]));
  }, [selectedTicker, health?.stock_rows]);

  useEffect(() => {
    let active = true;
    setBessLoading(true);
    void api
      .tradingBess(bessCap, bessFee, bessDeg, bessCycles)
      .then((res) => {
        if (active) setBess(res);
      })
      .catch(() => {
        if (active) setBess(null);
      })
      .finally(() => {
        if (active) setBessLoading(false);
      });
    return () => {
      active = false;
    };
  }, [bessCap, bessFee, bessDeg, bessCycles, health?.energy_rows]);

  useEffect(() => {
    void api.weatherAblation().then(setWeather).catch(() => setWeather(null));
    void api.opsStatus().then(setOps).catch(() => setOps(null));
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
      setAgentReport(await api.runAgent(q));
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
    const file = new File([new Blob([lines.join("\n")], { type: "text/csv" })], "beispiel_stromlast_48h.csv", {
      type: "text/csv",
    });
    try {
      setCsvResult(await api.analyzeCsv(file));
    } catch (e) {
      setError(e instanceof Error ? e.message : "CSV-Analyse fehlgeschlagen");
    }
  }

  return (
    <div className="grid-backdrop relative min-h-screen text-slate-100">
      <EnergyBackdrop />
      <Header
        tab={tab}
        onTabChange={selectTab}
        anomalyCount={health?.anomaly_rows ?? anomalies.length}
        syncing={syncing}
        onSync={() => void handleSync()}
      />

      <main className="relative z-10 mx-auto max-w-7xl space-y-5 px-6 py-5">
        {error && (
          <div className="rounded-xl border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        <HeroKpis
          kp={arena?.key_predictions}
          scorecards={arena?.scorecards}
          health={health}
          bess={bess}
          onJumpToTrading={() => selectTab("trading")}
        />

        {loading && !arena && <TabSkeleton label="Lade Live-Daten..." />}

        {tab === "arena" && arena && (
          <ArenaTab
            arena={arena}
            hours={hours}
            onHoursChange={setHours}
            showAllModels={showAllModels}
            onToggleAllModels={() => setShowAllModels((v) => !v)}
          />
        )}

        {tab === "trading" &&
          (bess ? (
            <TradingDeskTab
              bess={bess}
              bessLoading={bessLoading}
              weather={weather}
              bessCap={bessCap}
              onBessCapChange={setBessCap}
              bessFee={bessFee}
              onBessFeeChange={setBessFee}
              bessDeg={bessDeg}
              onBessDegChange={setBessDeg}
              bessCycles={bessCycles}
              onBessCyclesChange={setBessCycles}
            />
          ) : (
            <TabSkeleton label="Optimiere HiGHS-LP Batteriespeicher…" />
          ))}

        {tab === "stocks" &&
          (stockImpact ? (
            <StocksTab
              stockImpact={stockImpact}
              selectedTicker={selectedTicker}
              onSelectTicker={setSelectedTicker}
              stockSeries={stockSeries}
            />
          ) : (
            <TabSkeleton label="Lade Energie-Aktien Event-Study…" />
          ))}

        {tab === "agent" && (
          <AgentTab
            question={agentQuestion}
            onQuestionChange={setAgentQuestion}
            onRunAgent={(q) => void handleRunAgent(q)}
            loading={agentLoading}
            report={agentReport}
          />
        )}

        {tab === "anomalies" && <AnomaliesTab anomalies={anomalies} />}

        {tab === "csv" && (
          <OpsCsvTab
            ops={ops}
            csvResult={csvResult}
            onUploadCsv={(f) => {
              void api.analyzeCsv(f).then(setCsvResult).catch((err) => setError(String(err)));
            }}
            onSampleCsv={() => void handleSampleCsv()}
          />
        )}
      </main>
    </div>
  );
}

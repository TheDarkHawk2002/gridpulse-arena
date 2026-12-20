# ADR-007: Exakte HiGHS-LP BESS-Optimierung, DE-Feiertage & Modulares Refactoring

- **Status:** Accepted
- **Datum:** 2026-12-20

## Kontext

In der ersten Ausbaustufe des Trading Desks nutzte die BESS-Arbitrage-Simulation eine einfache Top-3-Stunden-Heuristik. Außerdem wuchsen `backend/app/main.py` (~394 Zeilen) und `frontend/src/App.tsx` (~1.277 Zeilen) zu Monolithen an, der Vite-Build meldete einen >500-kB-JS-Chunk, und bundesweite deutsche Feiertage fehlten als Kalender-Feature.

## Entscheidung

1. **Exaktes Linear Program (`scipy.optimize.linprog` / HiGHS) in `backend/app/ml/bess_lp.py`:**
   - Maximiert stündlichen Day-Ahead-Arbitrage-Ertrag unter exakten LFP-Physik- und Garantie-Nebenbedingungen: Leistungsbegrenzung ($0 \le c_t, d_t \le P_{\max}$), SoC-Grenzen ($10\%–90\%$), symmetrischer Wirkungsgrad ($\eta = \sqrt{0{,}88}$), LFP-Degradation (`8 €/MWh`), Handelsgebühren, max. `1,5` Zyklen/Tag sowie **End-of-Day-SoC-Neutralität** ($\text{SoC}_{\text{end}} \ge \text{SoC}_0$).
   - Erweitert den Expanding-Walk-Forward-Backtest um einen 24h-Dispatch- & SoC-Export (`latest_day_dispatch`), sodass Lade-/Entladebalken und Ladezustand synchron visualisiert werden.
2. **Exakter bundesweiter deutscher Feiertagskalender (`backend/app/ml/holidays.py`):**
   - Berechnet feste Feiertage (inkl. 24./25./26./31.12.) und bewegliche Osterfeiertage über die Gauß-Osterformel in `Europe/Berlin` und speist sie in Last- und Preis-Features ein.
3. **Sauberes Backend- & Frontend-Refactoring + Vite Code-Splitting:**
   - FastAPI-Routen in drei fokussierte `APIRouter`-Module (`routers/ops.py`, `routers/arena.py`, `routers/trading.py`) aufgeteilt (`main.py`: 84 Zeilen).
   - React-UI in 8 eigenständige Komponenten (`components/*.tsx`) und `utils/format.ts` zerlegt (`App.tsx`: 188 Zeilen).
   - `vite.config.ts` um `manualChunks` (`recharts`, `d3-vendor`, `react-vendor`, `icons`) erweitert → 0 Chunk-Warnungen, App-Bundle 44,6 kB (`10,5 kB` gzip).

## Konsequenzen

- **Positiv:** Realistische, mathematisch überprüfbare Trading-Physik (abgesichert durch 4 neue Unit-Tests in `test_bess_lp.py`), deutlich wartbarere Codebasis, schnellerer Frontend-Load und geringeres Risiko für Merge-Konflikte.
- **Abwägung:** Für stündliche Day-Ahead-Auktionen reicht ein kontinuierliches LP ohne binäre Variablen (simultanes Laden/Entladen ist bei positiven Gebühren/Degradation suboptimal und wird im Settlement zusätzlich bereinigt); für 15-Minuten-Intraday-Handel wäre eine Erweiterung auf MILP / stochastisches CVaR-LP der nächste Ausbauschritt.

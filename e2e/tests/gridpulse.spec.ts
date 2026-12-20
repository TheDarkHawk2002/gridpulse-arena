import { expect, test } from "@playwright/test";

test.describe("GridPulse Arena End-to-End", () => {
  test("renders 24h Peak, model ranking, limitations, live energy mix & EPEX heatmap", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "GridPulse Arena" })).toBeVisible();
    await expect(page.getByText("24h Peak")).toBeVisible();
    await expect(page.getByRole("cell", { name: /Ensemble \(PyTorch \+ GradientBoosting\)/i })).toBeVisible();
    await expect(page.getByText(/Limitationen:.*keine Werks-Fahrpläne/i)).toBeVisible();
    await expect(page.getByText("Live-Strommix")).toBeVisible();
    await expect(page.getByText(/EPEX Preis-Heatmap/i)).toBeVisible();
  });

  test("renders Trading Desk HiGHS LP dispatch, P&L bridge, limitations & weather ablation", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("tab", { name: "Trading Desk" }).click();
    await expect(page.getByText(/Kumulierte P&L/i)).toBeVisible();
    await expect(page.getByText(/24h LP-Dispatch & SoC/i)).toBeVisible();
    await expect(page.getByText("ML-Prognose + HiGHS LP")).toBeVisible();
    await expect(page.getByText(/Limitationen:.*nur Day-Ahead/i)).toBeVisible();
    await expect(page.getByText(/Open-Meteo Wetter-Ablation/i)).toBeVisible();
  });

  test("renders Aktien event study and switches ticker", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("tab", { name: "Aktien" }).click();
    await expect(page.getByText("RWE AG")).toBeVisible();
    await expect(page.getByText("BASF SE")).toBeVisible();
    await page.getByRole("button", { name: "BASF" }).click();
    await expect(page.getByText(/BAS\.DE vs\. EPEX/i)).toBeVisible();
  });

  test("executes KI-Agent and displays 4 read-only tool trace steps", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("tab", { name: "KI-Agent" }).click();
    await page.getByRole("button", { name: /Agent starten/i }).click();
    await expect(page.getByText("#1 query_energy_summary()")).toBeVisible();
    await expect(page.getByText("#4 get_stock_event_impact()")).toBeVisible();
    await expect(page.getByText(/Keine Anlageberatung/i)).toBeVisible();
  });

  test("filters Anomalien and runs 1-click CSV demo + Ops status", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("tab", { name: /Anomalien/i }).click();
    await expect(page.getByText("Netz-Anomalien")).toBeVisible();
    await page.getByRole("tab", { name: "Betrieb" }).click();
    await expect(page.getByText("SMARD Feed")).toBeVisible();
    await expect(page.getByText("Model-Drift")).toBeVisible();
    await page.getByRole("button", { name: /1-Klick Beispiel-CSV/i }).click();
    await expect(page.getByText("ML Ridge MAE")).toBeVisible();
    await expect(page.getByText(/ADR-007:/i)).toBeVisible();
  });
});

import { expect, test } from "@playwright/test";

test.describe("GridPulse Arena End-to-End", () => {
  test("renders Key Predictions, 24h forecast & model ranking", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "GridPulse Arena" })).toBeVisible();
    await expect(page.getByText("24h Peak-Prognose")).toBeVisible();
    await expect(page.getByRole("cell", { name: /Ensemble \(PyTorch \+ GradientBoosting\)/i })).toBeVisible();
    await expect(page.getByRole("cell", { name: /PyTorch Residual-Netz/i })).toBeVisible();
  });

  test("renders Trading Desk (BESS) HiGHS LP dispatch, P&L & Open-Meteo Weather Ablation", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /Trading Desk \(BESS\)/i }).click();
    await expect(page.getByText(/Batteriespeicher-Arbitrage: Kumulierte P&L/i)).toBeVisible();
    await expect(page.getByText(/24h HiGHS LP-Dispatch & Ladezustand/i)).toBeVisible();
    await expect(page.getByText("ML-Prognose + HiGHS LP-Bot")).toBeVisible();
    await expect(page.getByText(/Open-Meteo Wetter/i)).toBeVisible();
  });

  test("renders Aktien-Impact event study and switches ticker", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /Aktien-Impact/i }).click();
    await expect(page.getByText("RWE AG")).toBeVisible();
    await expect(page.getByText("BASF SE")).toBeVisible();
    await page.getByRole("button", { name: "BASF" }).click();
    await expect(page.getByText(/BAS\.DE Kurs vs\. deutscher Strompreis/i)).toBeVisible();
  });

  test("executes KI-Agent and displays 4 read-only tool trace steps", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /KI-Agent/i }).click();
    await page.getByRole("button", { name: /Agent starten/i }).click();
    await expect(page.getByText("#1 query_energy_summary()")).toBeVisible();
    await expect(page.getByText("#4 get_stock_event_impact()")).toBeVisible();
    await expect(page.getByText(/Keine Anlageberatung/i)).toBeVisible();
  });

  test("runs 1-click CSV demo and shows ops status & architecture decisions", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /Betrieb & CSV/i }).click();
    await expect(page.getByText("SMARD Feed-Status")).toBeVisible();
    await expect(page.getByText(/Model-Drift/i)).toBeVisible();
    await page.getByRole("button", { name: /1-Klick Beispiel-CSV testen/i }).click();
    await expect(page.getByText("ML Ridge MAE")).toBeVisible();
    await expect(page.getByText(/ADR-007:/i)).toBeVisible();
  });
});

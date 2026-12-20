import { expect, test } from "@playwright/test";

test.describe("GridPulse Arena End-to-End", () => {
  test("renders Prognose-Arena with SMARD, HistGradientBoosting & PyTorch scorecards", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "GridPulse Arena" })).toBeVisible();
    await expect(page.getByRole("cell", { name: "Eigenes ML-Modell (HistGradientBoosting)" })).toBeVisible();
    await expect(page.getByRole("cell", { name: "Eigenes PyTorch-Netz (GridLoadMLP)" })).toBeVisible();
    await expect(page.getByRole("cell", { name: "Offizielle SMARD-Prognose" })).toBeVisible();
  });

  test("renders Aktien-Impact event study and switches ticker", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /Aktien-Impact & Backtest/i }).click();
    await expect(page.getByText("Ehrlicher Realitaets-Check (Event-Study)")).toBeVisible();
    await expect(page.getByText("RWE AG")).toBeVisible();
    await expect(page.getByText("BASF SE")).toBeVisible();
    await page.getByRole("button", { name: /BAS\.DE/i }).click();
    await expect(page.getByText(/Aktienkurs vs\. taeglicher deutscher Strompreis \(BAS\.DE\)/i)).toBeVisible();
  });

  test("executes KI-Analyse-Agent and displays 4 read-only tool trace steps", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /KI-Analyse-Agent/i }).click();
    await page.getByRole("button", { name: /Agent ausfuehren/i }).click();
    await expect(page.getByText("#1 query_energy_summary()")).toBeVisible();
    await expect(page.getByText("#4 get_stock_event_impact()")).toBeVisible();
    await expect(page.getByText(/Keine Anlageberatung/i)).toBeVisible();
  });

  test("runs 1-click CSV demo and shows architecture decisions", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /CSV-Test & Architektur/i }).click();
    await page.getByRole("button", { name: /1-Klick Beispiel-CSV testen/i }).click();
    await expect(page.getByText(/beispiel_stromlast_48h\.csv/i)).toBeVisible();
    await expect(page.getByText("ADR-006 PyTorch, Prometheus, K8s & Playwright:")).toBeVisible();
  });
});

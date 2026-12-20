export type TabId = "arena" | "trading" | "stocks" | "agent" | "anomalies" | "csv";

export const PRESET_QUESTIONS = [
  { label: "Markt & Aktien", query: "Aktuelle Strompreis-Anomalien, ML-Vergleich & Aktien-Einschaetzung" },
  { label: "RWE & BASF", query: "Wie reagieren RWE & BASF historisch auf Preisspitzen?" },
  { label: "PyTorch vs. SMARD", query: "Wo gewinnt unser PyTorch-Modell gegen die SMARD-Prognose?" },
] as const;

export const TOOLTIP_STYLE = {
  backgroundColor: "#0a1020",
  borderColor: "#1e293b",
  borderRadius: "10px",
  fontSize: 12,
};

export function fmtTime(iso: string): string {
  return new Intl.DateTimeFormat("de-DE", {
    timeZone: "Europe/Berlin",
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso));
}

export function toGw(mwh: number | null | undefined): number | null {
  return mwh == null ? null : Math.round((mwh / 1000) * 100) / 100;
}

export function downloadFile(filename: string, content: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

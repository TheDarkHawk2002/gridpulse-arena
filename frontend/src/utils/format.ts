export type TabId = "arena" | "trading" | "stocks" | "agent" | "anomalies" | "csv";

export const PRESET_QUESTIONS = [
  "Aktuelle Strompreis-Anomalien, ML-Vergleich & Aktien-Einschaetzung",
  "Wie reagieren RWE & BASF historisch auf Preisspitzen?",
  "Wo gewinnt unser Ensemble gegen die SMARD-Prognose?",
];

export const TOOLTIP_STYLE = {
  backgroundColor: "#0b1220",
  borderColor: "#334155",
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

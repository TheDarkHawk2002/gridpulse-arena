export function EnergyBackdrop() {
  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 z-0 overflow-hidden">
      {/* Subtle High-Voltage Lightning Watermark (Top Right) */}
      <svg
        viewBox="0 0 240 240"
        className="absolute -right-8 top-12 h-72 w-72 opacity-[0.045]"
        fill="none"
      >
        <defs>
          <linearGradient id="bgBolt" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#facc15" />
            <stop offset="55%" stopColor="#10b981" />
            <stop offset="100%" stopColor="#38bdf8" />
          </linearGradient>
        </defs>
        <path
          d="M138 14L52 132h62l-14 94 88-118h-62l12-94z"
          stroke="url(#bgBolt)"
          strokeWidth="3"
          fill="url(#bgBolt)"
          fillOpacity="0.22"
        />
      </svg>

      {/* Subtle Power-Grid Transmission Nodes & 50Hz AC Wave (Bottom Left) */}
      <svg
        viewBox="0 0 420 140"
        className="absolute -left-6 bottom-4 h-36 w-[420px] opacity-[0.055]"
        fill="none"
      >
        <path
          d="M0 70 Q 35 15, 70 70 T 140 70 T 210 70 T 280 70 T 350 70 T 420 70"
          stroke="#34d399"
          strokeWidth="2"
        />
        <path
          d="M0 70 Q 35 125, 70 70 T 140 70 T 210 70 T 280 70 T 350 70 T 420 70"
          stroke="#facc15"
          strokeWidth="1.2"
          strokeDasharray="4 6"
        />
        <circle cx="70" cy="70" r="3" fill="#facc15" />
        <circle cx="210" cy="70" r="3" fill="#34d399" />
        <circle cx="350" cy="70" r="3" fill="#38bdf8" />
      </svg>
    </div>
  );
}

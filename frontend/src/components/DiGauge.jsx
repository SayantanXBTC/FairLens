/**
 * Semicircle arc gauge for Disparate Impact.
 * Arc path: M 20 90 A 80 80 0 0 1 180 90  (center 100,90 r=80)
 * Threshold at t=0.8 → angle 36° from positive-x axis.
 */
export default function DiGauge({ value }) {
  const di    = value != null ? Number(value) : null
  const pct   = di != null ? Math.max(0, Math.min(1, di)) : 0
  const color = di == null ? '#C8BFB2'
              : di >= 0.8  ? '#166534'
              : di >= 0.6  ? '#92400E'
              :               '#B91C1C'

  const a08    = (36 * Math.PI) / 180
  const outerR = 80, innerR = 72
  const tx     = 100 + outerR * Math.cos(a08)
  const ty     = 90  - outerR * Math.sin(a08)
  const txi    = 100 + innerR * Math.cos(a08)
  const tyi    = 90  - innerR * Math.sin(a08)
  const lblX   = 100 + 93 * Math.cos(a08)
  const lblY   = 90  - 93 * Math.sin(a08)

  const verdict = di == null ? ''
                : di >= 0.8  ? 'Above the required minimum'
                : di >= 0.6  ? 'Below the minimum — review needed'
                :               'Well below the minimum — action required'

  return (
    <div className="flex flex-col items-center w-full">
      <svg viewBox="0 0 200 110" className="w-full max-w-[260px]">
        {/* Background track */}
        <path
          d="M 20 90 A 80 80 0 0 1 180 90"
          pathLength="100"
          stroke="#E8E0D0"
          strokeWidth="10"
          fill="none"
          strokeLinecap="round"
        />

        {/* Colored arc */}
        <path
          d="M 20 90 A 80 80 0 0 1 180 90"
          pathLength="100"
          stroke={color}
          strokeWidth="10"
          fill="none"
          strokeLinecap="round"
          strokeDasharray={`${pct * 100} 100`}
          style={{ transition: 'stroke-dasharray 1.4s cubic-bezier(0.4,0,0.2,1), stroke 0.3s' }}
        />

        {/* 0.8 threshold tick */}
        <line x1={txi} y1={tyi} x2={tx} y2={ty} stroke="#C8BFB2" strokeWidth="2" strokeLinecap="round" />
        <text x={lblX + 2} y={lblY - 3} textAnchor="middle" fill="#9C8E82" fontSize="6.5" fontFamily="DM Mono, monospace">
          min
        </text>

        {/* DI value — large serif number */}
        <text x="100" y="79" textAnchor="middle" fill="#1A1410"
          fontSize="26" fontFamily="Libre Baskerville, Georgia, serif" fontWeight="700">
          {di != null ? di.toFixed(2) : '—'}
        </text>

        {/* Label */}
        <text x="100" y="96" textAnchor="middle" fill="#9C8E82" fontSize="6" fontFamily="DM Mono, monospace" letterSpacing="1.5">
          DISPARATE IMPACT
        </text>

        {/* Range labels */}
        <text x="17"  y="106" textAnchor="middle" fill="#C8BFB2" fontSize="7" fontFamily="DM Mono, monospace">0</text>
        <text x="183" y="106" textAnchor="middle" fill="#C8BFB2" fontSize="7" fontFamily="DM Mono, monospace">1</text>
      </svg>

      <p className="text-xs mt-2 text-center" style={{ color, fontFamily: 'DM Mono, monospace' }}>
        {verdict}
      </p>
    </div>
  )
}

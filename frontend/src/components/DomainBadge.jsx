const META = {
  job:  { label: 'Hiring Review',  law: 'Employment Law',  color: '#1E3A5F' },
  loan: { label: 'Loan Review',    law: 'Lending Law',     color: '#1A4731' },
}

export default function DomainBadge({ domain, showRegulation = true }) {
  const m = META[domain] ?? META.job
  return (
    <span
      className="inline-flex items-center gap-2 text-xs px-3 py-1"
      style={{
        fontFamily: 'DM Mono, monospace',
        background: `${m.color}0F`,
        color: m.color,
        border: `1px solid ${m.color}30`,
        borderRadius: '2px',
      }}
    >
      <span className="font-medium tracking-wide">{m.label}</span>
      {showRegulation && (
        <>
          <span style={{ color: `${m.color}40` }}>—</span>
          <span style={{ color: `${m.color}90` }}>{m.law}</span>
        </>
      )}
    </span>
  )
}

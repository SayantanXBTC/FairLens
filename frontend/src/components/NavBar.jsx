import { Link, useLocation } from 'react-router-dom'

const DOMAIN_COLOR = { job: '#1E3A5F', loan: '#1A4731' }
const DOMAIN_LABEL = { job: 'Hiring', loan: 'Lending' }

export default function NavBar({ domain, backTo, backLabel }) {
  const location = useLocation()
  const isHome   = location.pathname === '/'

  return (
    <header style={{ borderBottom: '1px solid #DDD5C8', background: '#FDFAF7', position: 'sticky', top: 0, zIndex: 40 }}>
      <div className="max-w-4xl mx-auto px-6 py-4 flex items-center justify-between gap-4">

        {/* Left: logo or back link */}
        <div className="flex items-center gap-3 min-w-0">
          {backTo ? (
            <Link
              to={backTo}
              className="flex items-center gap-2 text-sm transition-colors flex-shrink-0"
              style={{ fontFamily: 'DM Mono, monospace', color: '#9C8E82' }}
            >
              <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" className="w-3.5 h-3.5">
                <path d="M13 8H3M7 4L3 8l4 4" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              {backLabel ?? 'Back'}
            </Link>
          ) : (
            <Link to="/" className="flex items-center gap-2.5 min-w-0">
              <ScalesLogo />
              <div className="min-w-0">
                <p className="text-sm font-bold leading-none tracking-tight" style={{ fontFamily: 'Libre Baskerville, Georgia, serif', color: '#1A1410' }}>
                  FairLens
                </p>
                <p className="text-xs leading-none mt-0.5" style={{ fontFamily: 'DM Mono, monospace', color: '#C8BFB2' }}>
                  bias audit tool
                </p>
              </div>
            </Link>
          )}
        </div>

        {/* Right: domain pill + nav links */}
        <div className="flex items-center gap-3 flex-shrink-0">
          {domain && DOMAIN_COLOR[domain] && (
            <DomainPill domain={domain} />
          )}
          {isHome && (
            <Link
              to="/history"
              className="text-xs transition-colors"
              style={{ fontFamily: 'DM Mono, monospace', color: '#9C8E82' }}
            >
              Past audits →
            </Link>
          )}
          {!isHome && !backTo && (
            <Link
              to="/history"
              className="text-xs transition-colors"
              style={{ fontFamily: 'DM Mono, monospace', color: '#C8BFB2' }}
            >
              History
            </Link>
          )}
        </div>
      </div>
    </header>
  )
}

export function DomainPill({ domain }) {
  const color = DOMAIN_COLOR[domain]
  if (!color) return null
  return (
    <span
      className="text-xs px-2.5 py-1 flex items-center gap-1.5"
      style={{
        fontFamily:   'DM Mono, monospace',
        background:   `${color}0F`,
        color,
        border:       `1px solid ${color}30`,
        borderRadius: '2px',
        letterSpacing: '0.03em',
      }}
    >
      <span
        className="inline-block w-1.5 h-1.5 rounded-full flex-shrink-0"
        style={{ background: color }}
      />
      {DOMAIN_LABEL[domain]}
    </span>
  )
}

function ScalesLogo() {
  return (
    <svg viewBox="0 0 32 32" fill="none" className="w-7 h-7 flex-shrink-0">
      <line x1="16" y1="3" x2="16" y2="29" stroke="#1A1410" strokeWidth="1.4" strokeLinecap="round" />
      <line x1="8"  y1="3" x2="24" y2="3"  stroke="#1A1410" strokeWidth="1.4" strokeLinecap="round" />
      <line x1="16" y1="3" x2="6"  y2="11" stroke="#1A1410" strokeWidth="1.4" strokeLinecap="round" />
      <line x1="16" y1="3" x2="26" y2="11" stroke="#1A1410" strokeWidth="1.4" strokeLinecap="round" />
      <path d="M3 11 Q6 17.5 9.5 11"    stroke="#1E3A5F" strokeWidth="1.4" fill="rgba(30,58,95,0.12)"  strokeLinecap="round" />
      <path d="M22.5 11 Q26 17.5 29 11" stroke="#1A4731" strokeWidth="1.4" fill="rgba(26,71,49,0.12)"  strokeLinecap="round" />
      <line x1="11" y1="29" x2="21" y2="29" stroke="#1A1410" strokeWidth="1.4" strokeLinecap="round" />
    </svg>
  )
}

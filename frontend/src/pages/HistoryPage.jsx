import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { getAudits } from '../services/api.js'
import NavBar from '../components/NavBar.jsx'

const DOMAIN_COLOR = { job: '#1E3A5F', loan: '#1A4731' }
const DOMAIN_LABEL = { job: 'Hiring', loan: 'Lending' }
const RISK_COLOR   = { low: '#166534', medium: '#92400E', high: '#B91C1C' }
const RISK_BG      = { low: 'rgba(22,101,52,0.08)', medium: 'rgba(146,64,14,0.08)', high: 'rgba(185,28,28,0.08)' }
const RISK_LABEL   = { low: 'Low risk', medium: 'Needs review', high: 'Action needed' }

const TABS = [
  { id: 'all',  label: 'All' },
  { id: 'job',  label: 'Hiring' },
  { id: 'loan', label: 'Lending' },
]

function formatDate(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('en-US', {
    month: 'short', day: 'numeric', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  })
}

export default function HistoryPage() {
  const [tab,     setTab]     = useState('all')
  const [audits,  setAudits]  = useState([])
  const [loading, setLoading] = useState(true)
  const [error,   setError]   = useState(null)

  useEffect(() => {
    setLoading(true)
    setError(null)
    getAudits(tab === 'all' ? null : tab)
      .then(setAudits)
      .catch((err) => setError(err.response?.data?.detail || 'Could not load history.'))
      .finally(() => setLoading(false))
  }, [tab])

  return (
    <div className="min-h-screen" style={{ background: '#F5F0E7' }}>
      <NavBar backTo="/" backLabel="Home" />

      <main className="max-w-4xl mx-auto px-6 py-10">

        {/* Page heading */}
        <div className="mb-8 anim-0">
          <p className="section-num mb-2">HISTORY</p>
          <h2 className="text-3xl font-bold" style={{ fontFamily: 'Libre Baskerville, Georgia, serif', color: '#1A1410' }}>
            Past audits
          </h2>
          <p className="mt-2 text-sm" style={{ fontFamily: 'DM Mono, monospace', color: '#7A6E64' }}>
            Every bias check you have run, newest first.
          </p>
        </div>

        {/* Tab bar */}
        <div
          className="flex items-end gap-0 mb-6"
          style={{ borderBottom: '1px solid #DDD5C8' }}
        >
          {TABS.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              style={{
                fontFamily:   'DM Mono, monospace',
                fontSize:     '12px',
                padding:      '8px 16px',
                marginBottom: '-1px',
                background:   'none',
                border:       'none',
                borderBottom: tab === t.id ? '2px solid #1A1410' : '2px solid transparent',
                color:        tab === t.id ? '#1A1410' : '#9C8E82',
                cursor:       'pointer',
                transition:   'color 0.1s, border-color 0.1s',
              }}
            >
              {t.label}
            </button>
          ))}
        </div>

        {/* Loading */}
        {loading && (
          <div className="flex items-center justify-center gap-3 py-16 text-sm" style={{ fontFamily: 'DM Mono, monospace', color: '#9C8E82' }}>
            <svg className="w-4 h-4 spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="12" cy="12" r="10" strokeOpacity="0.25" />
              <path d="M12 2a10 10 0 0 1 10 10" strokeLinecap="round" />
            </svg>
            Loading…
          </div>
        )}

        {/* Error */}
        {!loading && error && (
          <p className="py-8 text-center text-sm" style={{ fontFamily: 'DM Mono, monospace', color: '#B91C1C' }}>{error}</p>
        )}

        {/* Empty state */}
        {!loading && !error && audits.length === 0 && (
          <div className="text-center py-16">
            <p className="text-sm mb-5" style={{ fontFamily: 'DM Mono, monospace', color: '#9C8E82' }}>
              No audits yet.
            </p>
            <Link
              to="/"
              className="inline-flex items-center gap-2 text-xs px-4 py-2.5 transition-all duration-100"
              style={{
                fontFamily:   'DM Mono, monospace',
                background:   '#1A1410',
                color:        '#FDFAF7',
                borderRadius: '2px',
              }}
            >
              Run your first bias check
              <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" className="w-3.5 h-3.5">
                <path d="M3 8h10M9 4l4 4-4 4" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </Link>
          </div>
        )}

        {/* Table */}
        {!loading && !error && audits.length > 0 && (
          <div className="card overflow-hidden anim-2">
            <table className="w-full">
              <thead>
                <tr style={{ borderBottom: '1px solid #EDE5D8', background: '#FAF8F4' }}>
                  {['File', 'Type', 'Date', 'Risk', 'Score', ''].map((h, i) => (
                    <th
                      key={i}
                      className="px-5 py-3 text-left"
                      style={{
                        fontFamily:    'DM Mono, monospace',
                        fontSize:      '10px',
                        color:         '#9C8E82',
                        letterSpacing: '0.05em',
                        fontWeight:    500,
                      }}
                    >
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {audits.map((a, i) => (
                  <tr
                    key={a.audit_id}
                    style={{ borderBottom: i < audits.length - 1 ? '1px solid #EDE5D8' : 'none' }}
                  >
                    {/* Filename + status */}
                    <td className="px-5 py-4">
                      <p
                        className="text-sm truncate max-w-[180px]"
                        style={{ fontFamily: 'DM Mono, monospace', color: '#1A1410' }}
                        title={a.filename}
                      >
                        {a.filename || '—'}
                      </p>
                      <p className="text-xs mt-0.5 capitalize" style={{ fontFamily: 'DM Mono, monospace', color: '#C8BFB2' }}>
                        {a.status}
                      </p>
                    </td>

                    {/* Domain badge */}
                    <td className="px-5 py-4">
                      <span
                        className="text-xs px-2 py-0.5"
                        style={{
                          fontFamily:   'DM Mono, monospace',
                          background:   `${DOMAIN_COLOR[a.domain] ?? '#666'}0F`,
                          color:        DOMAIN_COLOR[a.domain] ?? '#666',
                          border:       `1px solid ${DOMAIN_COLOR[a.domain] ?? '#666'}25`,
                          borderRadius: '2px',
                        }}
                      >
                        {DOMAIN_LABEL[a.domain] ?? a.domain}
                      </span>
                    </td>

                    {/* Date */}
                    <td className="px-5 py-4">
                      <p className="text-xs" style={{ fontFamily: 'DM Mono, monospace', color: '#7A6E64' }}>
                        {formatDate(a.created_at)}
                      </p>
                    </td>

                    {/* Risk badge */}
                    <td className="px-5 py-4">
                      {a.risk_level ? (
                        <span
                          className="text-xs px-2 py-0.5"
                          style={{
                            fontFamily:   'DM Mono, monospace',
                            background:   RISK_BG[a.risk_level] ?? 'transparent',
                            color:        RISK_COLOR[a.risk_level] ?? '#666',
                            borderRadius: '2px',
                          }}
                        >
                          {RISK_LABEL[a.risk_level] ?? a.risk_level}
                        </span>
                      ) : (
                        <span style={{ fontFamily: 'DM Mono, monospace', fontSize: '12px', color: '#C8BFB2' }}>—</span>
                      )}
                    </td>

                    {/* DI score */}
                    <td className="px-5 py-4">
                      <p className="text-sm font-medium" style={{ fontFamily: 'DM Mono, monospace', color: '#1A1410' }}>
                        {a.disparate_impact != null ? a.disparate_impact.toFixed(2) : '—'}
                      </p>
                    </td>

                    {/* Action */}
                    <td className="px-5 py-4 text-right">
                      {a.status === 'completed' ? (
                        <Link
                          to={`/dashboard/${a.audit_id}?domain=${a.domain}`}
                          className="text-xs px-3 py-1.5 inline-block transition-all duration-100"
                          style={{
                            fontFamily:   'DM Mono, monospace',
                            background:   DOMAIN_COLOR[a.domain] ?? '#1A1410',
                            color:        '#fff',
                            borderRadius: '2px',
                          }}
                        >
                          View
                        </Link>
                      ) : (
                        <span className="text-xs" style={{ fontFamily: 'DM Mono, monospace', color: '#C8BFB2' }}>
                          {a.status === 'processing' || a.status === 'pending' ? 'In progress' : 'Failed'}
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </main>
    </div>
  )
}

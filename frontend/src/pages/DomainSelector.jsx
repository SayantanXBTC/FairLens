import { useNavigate } from 'react-router-dom'
import { useAllDomainConfigs } from '../hooks/useDomainConfig.js'
import NavBar from '../components/NavBar.jsx'

const DOMAIN_UI = {
  job: {
    color:   '#1E3A5F',
    num:     '01',
    title:   'Hiring Decision Review',
    plain:   'Check if your hiring model selects men and women at a similar rate. Catches bias before it becomes a legal problem.',
    items:   ['Are women selected at a fair rate compared to men?', 'Which parts of the model cause the most bias?', 'What is your legal risk if you deploy today?'],
  },
  loan: {
    color:   '#1A4731',
    num:     '02',
    title:   'Loan Decision Review',
    plain:   'Check if your loan model approves men and women at a similar rate. Finds patterns that could put you in violation of lending law.',
    items:   ['Are women approved at a fair rate compared to men?', 'Which features drive unfair decisions?', 'What is your regulatory exposure?'],
  },
}

export default function DomainSelector() {
  const navigate = useNavigate()
  const { loading, error } = useAllDomainConfigs()

  return (
    <div className="min-h-screen" style={{ background: '#F5F0E7' }}>
      <NavBar />

      <main className="max-w-3xl mx-auto px-6 py-14">

        {/* Page heading */}
        <div className="mb-12 anim-0">
          <p className="section-num mb-2">STEP 01 OF 03</p>
          <h2 className="text-3xl font-bold leading-tight" style={{ fontFamily: 'Libre Baskerville, Georgia, serif', color: '#1A1410' }}>
            What kind of model<br />are you auditing?
          </h2>
          <p className="mt-3 text-sm" style={{ fontFamily: 'DM Mono, monospace', color: '#7A6E64' }}>
            Pick the category that matches how your model is used. This sets the right legal standard and metrics for your audit.
          </p>
          <div className="mt-5 rule" />
        </div>

        {loading && (
          <div className="flex items-center gap-3 text-sm" style={{ fontFamily: 'DM Mono, monospace', color: '#9C8E82' }}>
            <svg className="w-4 h-4 spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="12" cy="12" r="10" strokeOpacity="0.25" />
              <path d="M12 2a10 10 0 0 1 10 10" strokeLinecap="round" />
            </svg>
            Loading…
          </div>
        )}

        {error && (
          <p className="text-sm" style={{ fontFamily: 'DM Mono, monospace', color: '#B91C1C' }}>
            Could not connect to the backend. Make sure the server is running.
          </p>
        )}

        {!loading && !error && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5 anim-2">
            {Object.entries(DOMAIN_UI).map(([id, ui]) => (
              <DomainCard key={id} id={id} ui={ui} onSelect={() => navigate(`/upload/${id}`)} />
            ))}
          </div>
        )}

        <p className="mt-12 text-xs anim-4" style={{ fontFamily: 'DM Mono, monospace', color: '#C8BFB2' }}>
          Upload your trained model file on the next step. We do the analysis automatically.
        </p>
      </main>
    </div>
  )
}

function DomainCard({ id, ui, onSelect }) {
  return (
    <button
      onClick={onSelect}
      className="card card-hover text-left w-full p-7 flex flex-col"
      style={{ borderTop: `3px solid ${ui.color}` }}
    >
      {/* Number + domain indicator */}
      <div className="flex items-center justify-between mb-5">
        <span className="section-num">{ui.num}</span>
        <span
          className="text-xs px-2 py-0.5"
          style={{
            fontFamily: 'DM Mono, monospace',
            background: `${ui.color}0F`,
            color: `${ui.color}CC`,
            border: `1px solid ${ui.color}25`,
            borderRadius: '2px',
          }}
        >
          {id === 'job' ? 'Hiring' : 'Lending'}
        </span>
      </div>

      {/* Title */}
      <h3
        className="text-xl font-bold mb-3 leading-snug"
        style={{ fontFamily: 'Libre Baskerville, Georgia, serif', color: '#1A1410' }}
      >
        {ui.title}
      </h3>

      {/* Plain description */}
      <p className="text-sm mb-6 leading-relaxed flex-1" style={{ fontFamily: 'DM Mono, monospace', color: '#7A6E64' }}>
        {ui.plain}
      </p>

      {/* What you'll learn */}
      <ul className="space-y-2 mb-7">
        {ui.items.map((item) => (
          <li key={item} className="flex items-start gap-2.5 text-xs" style={{ fontFamily: 'DM Mono, monospace', color: '#9C8E82' }}>
            <span className="mt-0.5 flex-shrink-0" style={{ color: ui.color }}>→</span>
            {item}
          </li>
        ))}
      </ul>

      {/* CTA */}
      <div
        className="flex items-center gap-2 text-sm font-medium pt-4"
        style={{ borderTop: '1px solid #EDE5D8', color: ui.color, fontFamily: 'DM Mono, monospace' }}
      >
        Start this audit
        <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" className="w-3.5 h-3.5">
          <path d="M3 8h10M9 4l4 4-4 4" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </div>
    </button>
  )
}


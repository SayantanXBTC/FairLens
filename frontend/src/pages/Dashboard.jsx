import { useState, useEffect, useRef, useCallback } from 'react'
import { useParams, useSearchParams, Link } from 'react-router-dom'
import axios from 'axios'
import NavBar from '../components/NavBar.jsx'
import DiGauge from '../components/DiGauge.jsx'
import ShapChart from '../components/ShapChart.jsx'
import ChatPanel from '../components/ChatPanel.jsx'

const DOMAIN_COLOR = { job: '#1E3A5F', loan: '#1A4731' }
const POLL_MS = 3000

/* Risk config — plain English messages */
const RISK = {
  low: {
    color:  '#166534',
    bg:     '#F0FAF4',
    border: '#BBF7D0',
    label:  'Low risk',
    msg:    'Your model treats both groups fairly by the standard legal measure. You can proceed with deployment, but keep monitoring outcomes after launch.',
  },
  medium: {
    color:  '#92400E',
    bg:     '#FFFBEB',
    border: '#FDE68A',
    label:  'Medium risk',
    msg:    'There is a noticeable difference in how the model treats each group. It is not severe enough to block deployment outright, but you should review the findings and consider adjustments before going live.',
  },
  high: {
    color:  '#B91C1C',
    bg:     '#FEF2F2',
    border: '#FECACA',
    label:  'High risk',
    msg:    'The model shows significant bias against one group. Deploying it as-is creates real legal and ethical risk. You should fix the underlying issues before using it in production.',
  },
}

const PIPELINE_STEPS = [
  'Downloading your model',
  'Loading the dataset',
  'Running the bias check',
  'Finding which features cause bias',
  'Writing the plain-English summary',
]

/* Metric label mapping — plain English */
const METRIC_LABELS = {
  statistical_parity_difference: 'Selection Rate Gap',
  equal_opportunity_difference:  'Opportunity Gap',
  average_odds_difference:       'Fairness Gap',
}

function fmt(val, decimals = 2) {
  if (val == null) return '—'
  return Number(val).toFixed(decimals)
}

function spdColor(val) {
  if (val == null) return '#9C8E82'
  const a = Math.abs(val)
  if (a <= 0.05) return '#166534'
  if (a <= 0.10) return '#92400E'
  return '#B91C1C'
}

/* ── Metric card ─────────────────────────────────────────────────────────────── */
function MetricCard({ label, sublabel, value, color, hint }) {
  return (
    <div className="card p-5">
      <p className="section-num mb-3">{label}</p>
      <p
        className="text-3xl font-bold mb-1"
        style={{ fontFamily: 'Libre Baskerville, Georgia, serif', color: color || '#1A1410' }}
      >
        {fmt(value)}
      </p>
      {sublabel && (
        <p className="text-xs mb-1" style={{ fontFamily: 'DM Mono, monospace', color: '#7A6E64' }}>{sublabel}</p>
      )}
      {hint && (
        <p className="text-xs" style={{ fontFamily: 'DM Mono, monospace', color: '#C8BFB2' }}>{hint}</p>
      )}
    </div>
  )
}

/* ── Processing pipeline steps ───────────────────────────────────────────────── */
function PipelineSteps({ currentStep }) {
  return (
    <div className="space-y-3 mt-8 text-left max-w-xs mx-auto">
      {PIPELINE_STEPS.map((step, i) => {
        const done    = i < currentStep
        const active  = i === currentStep
        const pending = i > currentStep
        return (
          <div key={step} className="flex items-center gap-3">
            <div
              className="w-5 h-5 flex-shrink-0 flex items-center justify-center"
              style={{
                background: done ? '#166534' : active ? '#1E3A5F' : 'transparent',
                border: pending ? '1px solid #DDD5C8' : 'none',
                borderRadius: '50%',
              }}
            >
              {done && (
                <svg viewBox="0 0 10 10" fill="none" stroke="white" strokeWidth="1.5" className="w-3 h-3">
                  <path d="M2 5l2 2 4-4" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              )}
              {active && <div className="w-2 h-2 rounded-full bg-white spin" />}
            </div>
            <span
              className="text-sm"
              style={{
                fontFamily: 'DM Mono, monospace',
                color: done ? '#C8BFB2' : active ? '#1A1410' : '#DDD5C8',
              }}
            >
              {step}
            </span>
          </div>
        )
      })}
    </div>
  )
}

/* ── Processing view ─────────────────────────────────────────────────────────── */
function ProcessingView({ domain, auditId, color, step }) {
  return (
    <div className="min-h-screen flex flex-col" style={{ background: '#F5F0E7' }}>
      <NavBar domain={domain} backTo={`/upload/${domain}`} backLabel="Upload" />
      <div className="flex-1 flex items-center justify-center px-6 py-16">
        <div className="max-w-sm w-full text-center anim-0">
          {/* Spinner */}
          <div className="flex justify-center mb-8">
            <svg className="w-16 h-16 spin" viewBox="0 0 80 80" fill="none" strokeWidth="3">
              <circle cx="40" cy="40" r="30" stroke="#EDE5D8" />
              <path d="M40 10a30 30 0 0 1 30 30" stroke={color} strokeLinecap="round" />
            </svg>
          </div>

          <h1
            className="text-2xl font-bold mb-2"
            style={{ fontFamily: 'Libre Baskerville, Georgia, serif', color: '#1A1410' }}
          >
            Checking your model…
          </h1>
          <p className="text-sm mb-1" style={{ fontFamily: 'DM Mono, monospace', color: '#9C8E82' }}>
            This usually takes under 30 seconds.
          </p>
          <p className="text-xs" style={{ fontFamily: 'DM Mono, monospace', color: '#C8BFB2' }}>
            Ref: {auditId}
          </p>

          <PipelineSteps currentStep={step} />
        </div>
      </div>
    </div>
  )
}

/* ── Results view ────────────────────────────────────────────────────────────── */
function ResultsView({ result, domain, color }) {
  const risk       = RISK[result.risk_level] ?? RISK.medium
  const metrics    = result.bias_metrics ?? {}
  const shap       = result.shap_explanation ?? {}
  const featureMap = shap.feature_importance ?? {}
  const timestamp  = result.timestamp ? new Date(result.timestamp).toLocaleDateString('en-GB', {
    day: '2-digit', month: 'short', year: 'numeric',
  }) : ''

  const domainMetric = domain === 'job'
    ? { key: 'equal_opportunity_difference',  value: metrics.equal_opportunity_difference }
    : { key: 'average_odds_difference',        value: metrics.average_odds_difference }

  const sortedFeatures = Object.entries(featureMap)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 8)

  return (
    <div className="min-h-screen" style={{ background: '#F5F0E7' }}>
      <NavBar domain={domain} backTo="/" backLabel="New audit" />

      <main className="max-w-4xl mx-auto px-6 py-10 space-y-8 anim-0">

        {/* ── Risk verdict ── */}
        <div
          className="p-6"
          style={{
            background: risk.bg,
            border: `1px solid ${risk.border}`,
            borderLeft: `4px solid ${risk.color}`,
            borderRadius: '3px',
          }}
        >
          <div className="flex items-start gap-4">
            <div
              className="w-8 h-8 flex-shrink-0 flex items-center justify-center rounded-full mt-0.5"
              style={{ background: `${risk.color}18`, color: risk.color }}
            >
              {result.risk_level === 'low'
                ? <CheckIcon />
                : result.risk_level === 'high'
                ? <XIcon />
                : <WarnIcon />}
            </div>
            <div>
              <p className="text-sm font-bold mb-1" style={{ fontFamily: 'Libre Baskerville, Georgia, serif', color: risk.color }}>
                {risk.label}
              </p>
              <p className="text-sm leading-relaxed" style={{ fontFamily: 'DM Mono, monospace', color: '#4A3F35' }}>
                {risk.msg}
              </p>
            </div>
          </div>
        </div>

        {/* ── Section 01: Disparate Impact ── */}
        <Section num="01" title="How unequal is the selection rate?">
          <p className="text-sm mb-6 leading-relaxed" style={{ fontFamily: 'DM Mono, monospace', color: '#7A6E64' }}>
            Disparate Impact measures how often women are selected compared to men.
            A score of 1.0 means both groups are selected at the same rate.
            The legal minimum is 0.8 — below that, the difference is considered discriminatory.
          </p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="card p-6">
              <DiGauge value={metrics.disparate_impact} />
            </div>
            <div className="flex flex-col gap-4">
              <MetricCard
                label="SELECTION RATE GAP"
                sublabel="How far above or below zero the selection rates differ"
                value={metrics.statistical_parity_difference}
                color={spdColor(metrics.statistical_parity_difference)}
                hint="Zero means equal. Negative means women are selected less."
              />
              <MetricCard
                label={METRIC_LABELS[domainMetric.key]?.toUpperCase() ?? domainMetric.key.toUpperCase()}
                sublabel={domain === 'job' ? 'Gap in qualifying candidates who are actually selected' : 'Gap across both approval and rejection decisions'}
                value={domainMetric.value}
                color={spdColor(domainMetric.value)}
                hint="Closer to zero is better."
              />
            </div>
          </div>
        </Section>

        {/* ── Section 02: Feature analysis ── */}
        {sortedFeatures.length > 0 && (
          <Section num="02" title="What is driving the bias?">
            <p className="text-sm mb-6 leading-relaxed" style={{ fontFamily: 'DM Mono, monospace', color: '#7A6E64' }}>
              These are the features in your model that have the biggest influence on its decisions.
              Features that affect men and women differently are more likely to cause bias.
              The longer the bar, the more influence that feature has.
            </p>
            <div className="card p-6">
              <ShapChart features={sortedFeatures} color={color} />
            </div>
            {shap.top_biased_features?.length > 0 && (
              <div className="mt-4">
                <p className="text-xs mb-2" style={{ fontFamily: 'DM Mono, monospace', color: '#9C8E82', letterSpacing: '0.05em' }}>
                  FEATURES MOST LIKELY CAUSING BIAS
                </p>
                <div className="flex flex-wrap gap-2">
                  {shap.top_biased_features.map((f) => (
                    <span
                      key={f}
                      className="text-xs px-2.5 py-1"
                      style={{
                        fontFamily: 'DM Mono, monospace',
                        background: `${color}0F`,
                        color,
                        border: `1px solid ${color}25`,
                        borderRadius: '2px',
                      }}
                    >
                      {f}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </Section>
        )}

        {/* ── Section 03: AI summary ── */}
        {result.gemini_summary && (
          <Section num="03" title="Plain-English summary">
            <div className="card p-6">
              <p className="text-sm leading-relaxed whitespace-pre-line" style={{ fontFamily: 'DM Mono, monospace', color: '#4A3F35' }}>
                {result.gemini_summary}
              </p>
            </div>
          </Section>
        )}

        {/* ── Section 04: Ask a question ── */}
        <Section num="04" title="Ask about these results">
          <ChatPanel auditId={result.audit_id} domain={domain} color={color} />
        </Section>

        {/* ── Actions ── */}
        <div className="flex flex-wrap gap-3 pb-10 rule pt-6">
          <a
            href={`/api/v1/report/${result.audit_id}`}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-2 px-4 py-2.5 text-sm transition-all duration-150"
            style={{
              fontFamily:   'DM Mono, monospace',
              background:   '#FDFAF7',
              color:        '#4A3F35',
              border:       '1px solid #DDD5C8',
              borderRadius: '3px',
            }}
          >
            <DownloadIcon />
            Download PDF report
          </a>
          <Link
            to={`/upload/${domain}`}
            className="flex items-center gap-2 px-4 py-2.5 text-sm transition-all duration-150"
            style={{
              fontFamily:   'DM Mono, monospace',
              background:   `${color}0F`,
              color,
              border:       `1px solid ${color}25`,
              borderRadius: '3px',
            }}
          >
            <UploadIcon />
            Upload another model
          </Link>
        </div>
      </main>
    </div>
  )
}

/* ── Failed view ─────────────────────────────────────────────────────────────── */
function FailedView({ auditId, errorMsg }) {
  return (
    <div className="min-h-screen flex flex-col" style={{ background: '#F5F0E7' }}>
      <NavBar backTo="/" backLabel="Home" />
      <div className="flex-1 flex items-center justify-center px-6 py-16">
        <div className="card max-w-md w-full p-10 text-center anim-0" style={{ borderTop: '3px solid #B91C1C' }}>
          <div
            className="w-10 h-10 rounded-full flex items-center justify-center mx-auto mb-5"
            style={{ background: 'rgba(185,28,28,0.08)', color: '#B91C1C' }}
          >
            <XIcon />
          </div>
          <h1 className="text-2xl font-bold mb-3" style={{ fontFamily: 'Libre Baskerville, Georgia, serif', color: '#1A1410' }}>
            Analysis failed
          </h1>
          <p className="text-xs mb-4" style={{ fontFamily: 'DM Mono, monospace', color: '#C8BFB2' }}>
            Ref: {auditId}
          </p>
          {errorMsg && (
            <div
              className="mt-2 px-4 py-3 text-sm text-left leading-relaxed"
              style={{
                fontFamily:   'DM Mono, monospace',
                background:   'rgba(185,28,28,0.05)',
                border:       '1px solid rgba(185,28,28,0.18)',
                borderRadius: '2px',
                color:        '#B91C1C',
              }}
            >
              {errorMsg}
            </div>
          )}
          <Link
            to="/"
            className="inline-block mt-8 text-sm transition-colors"
            style={{ fontFamily: 'DM Mono, monospace', color: '#9C8E82' }}
          >
            ← Start a new audit
          </Link>
        </div>
      </div>
    </div>
  )
}

/* ── Section wrapper ─────────────────────────────────────────────────────────── */
function Section({ num, title, children }) {
  return (
    <section>
      <div className="flex items-baseline gap-3 mb-5">
        <span className="section-num">{num} —</span>
        <h2 className="text-xl font-bold" style={{ fontFamily: 'Libre Baskerville, Georgia, serif', color: '#1A1410' }}>
          {title}
        </h2>
      </div>
      {children}
    </section>
  )
}

/* ── Tiny icon components ─────────────────────────────────────────────────────── */
function CheckIcon() {
  return (
    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" className="w-4 h-4">
      <path d="M3 8l3 3 7-7" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}
function WarnIcon() {
  return (
    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" className="w-4 h-4">
      <path d="M8 6v4M8 11.5v.5" strokeLinecap="round" />
      <path d="M2 13L8 3l6 10H2z" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}
function XIcon() {
  return (
    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" className="w-4 h-4">
      <path d="M4 4l8 8M12 4l-8 8" strokeLinecap="round" />
    </svg>
  )
}
function DownloadIcon() {
  return (
    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-3.5 h-3.5">
      <path d="M8 2v8M5 7l3 3 3-3M2 12h12" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}
function UploadIcon() {
  return (
    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-3.5 h-3.5">
      <path d="M8 10V2M5 5l3-3 3 3M2 12h12" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

/* ── Main Dashboard ──────────────────────────────────────────────────────────── */
export default function Dashboard() {
  const { auditId }   = useParams()
  const [params]      = useSearchParams()
  const domainParam   = params.get('domain') || 'job'

  const [status,   setStatus]   = useState('pending')
  const [result,   setResult]   = useState(null)
  const [domain,   setDomain]   = useState(domainParam)
  const [errorMsg, setErrorMsg] = useState(null)
  const [step,     setStep]     = useState(0)

  const pollRef    = useRef(null)
  const stepRef    = useRef(null)
  const triggered  = useRef(false)

  const startStepAnimation = useCallback(() => {
    if (stepRef.current) return
    stepRef.current = setInterval(() => {
      setStep((s) => Math.min(s + 1, PIPELINE_STEPS.length - 1))
    }, 4000)
  }, [])

  const stopStepAnimation = useCallback(() => {
    if (stepRef.current) { clearInterval(stepRef.current); stepRef.current = null }
  }, [])

  const poll = useCallback(async () => {
    try {
      const { data } = await axios.get(`/api/v1/analyse/${auditId}`)
      const s = data.status ?? (data.audit_id ? 'completed' : 'pending')

      if (s === 'completed' || data.bias_metrics) {
        clearInterval(pollRef.current)
        stopStepAnimation()
        if (data.domain) setDomain(data.domain)
        setResult(data)
        setStatus('completed')
        return
      }
      if (s === 'failed') {
        clearInterval(pollRef.current)
        stopStepAnimation()
        setErrorMsg(data.error || 'Unknown error during analysis.')
        setStatus('failed')
        return
      }
      setStatus(s)
    } catch (err) {
      if (err.response?.status === 500) {
        clearInterval(pollRef.current)
        stopStepAnimation()
        setErrorMsg(err.response.data?.detail || 'Analysis failed.')
        setStatus('failed')
      }
    }
  }, [auditId, stopStepAnimation])

  useEffect(() => {
    if (!auditId) return
    if (!triggered.current) {
      triggered.current = true
      axios.post('/api/v1/analyse', { audit_id: auditId, domain: domainParam })
        .catch((err) => {
          if (err.response?.status !== 409) console.warn('Trigger failed:', err.response?.data)
        })
    }
    setStatus('processing')
    startStepAnimation()
    poll()
    pollRef.current = setInterval(poll, POLL_MS)
    return () => {
      clearInterval(pollRef.current)
      stopStepAnimation()
    }
  }, [auditId]) // eslint-disable-line react-hooks/exhaustive-deps

  const color = DOMAIN_COLOR[domain] ?? DOMAIN_COLOR.job

  if (status === 'failed')              return <FailedView auditId={auditId} errorMsg={errorMsg} />
  if (status === 'completed' && result) return <ResultsView result={result} domain={domain} color={color} />
  return <ProcessingView domain={domain} auditId={auditId} color={color} step={step} />
}

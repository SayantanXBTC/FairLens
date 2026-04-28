import { useState, useRef, useCallback } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import axios from 'axios'
import NavBar from '../components/NavBar.jsx'
import { useDomainConfig } from '../hooks/useDomainConfig.js'

const MODEL_ACCEPT = '.pkl,.h5,.pt,.pth,.json,.ubj'

const FALLBACK_META = {
  job:  { chart_color: '#1E3A5F', regulation: 'Employment Law' },
  loan: { chart_color: '#1A4731', regulation: 'Lending Law' },
}

function formatBytes(bytes) {
  if (bytes < 1024)        return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function DropZone({ label, hint, accept, file, onFile, required, color, optional }) {
  const [dragging, setDragging] = useState(false)
  const inputRef = useRef(null)

  const handleDrop = useCallback((e) => {
    e.preventDefault()
    setDragging(false)
    const f = e.dataTransfer.files[0]
    if (f) onFile(f)
  }, [onFile])

  const handleDragOver = useCallback((e) => { e.preventDefault(); setDragging(true) }, [])
  const handleDragLeave = useCallback(() => setDragging(false), [])

  const borderColor = dragging ? color : file ? `${color}80` : '#DDD5C8'
  const bgColor     = dragging ? `${color}08` : file ? `${color}05` : '#FDFAF7'

  return (
    <div className="flex-1">
      <label
        className="block text-xs mb-2"
        style={{ fontFamily: 'DM Mono, monospace', color: '#7A6E64', letterSpacing: '0.05em' }}
      >
        {label}
        {required && <span style={{ color }} className="ml-1">*</span>}
        {optional && <span style={{ color: '#C8BFB2' }} className="ml-1">(optional)</span>}
      </label>

      <div
        role="button"
        tabIndex={0}
        onClick={() => inputRef.current?.click()}
        onKeyDown={(e) => e.key === 'Enter' && inputRef.current?.click()}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        className="relative border-2 border-dashed transition-all duration-150 cursor-pointer min-h-[140px] flex flex-col items-center justify-center gap-3 px-4 py-5 text-center select-none"
        style={{ borderColor, background: bgColor, borderRadius: '3px' }}
      >
        {file ? (
          <>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className="w-5 h-5" style={{ color }}>
              <path d="M9 12l2 2 4-4" strokeLinecap="round" strokeLinejoin="round" />
              <circle cx="12" cy="12" r="9" />
            </svg>
            <div>
              <p className="text-sm font-medium max-w-[180px] truncate" style={{ fontFamily: 'DM Mono, monospace', color: '#1A1410' }}>{file.name}</p>
              <p className="text-xs mt-0.5" style={{ fontFamily: 'DM Mono, monospace', color }}>{formatBytes(file.size)}</p>
            </div>
            <button
              onClick={(e) => { e.stopPropagation(); onFile(null) }}
              className="absolute top-2.5 right-2.5 transition-colors"
              style={{ color: '#C8BFB2' }}
              aria-label="Remove file"
            >
              <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" className="w-3.5 h-3.5">
                <path d="M4 4l8 8M12 4l-8 8" strokeLinecap="round" />
              </svg>
            </button>
          </>
        ) : (
          <>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className="w-6 h-6" style={{ color: '#C8BFB2' }}>
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" strokeLinecap="round" />
              <polyline points="17 8 12 3 7 8" strokeLinecap="round" strokeLinejoin="round" />
              <line x1="12" y1="3" x2="12" y2="15" strokeLinecap="round" />
            </svg>
            <div className="space-y-1">
              <p className="text-xs" style={{ fontFamily: 'DM Mono, monospace', color: '#9C8E82' }}>
                Drop here or <span style={{ color }}>browse files</span>
              </p>
              {hint && <p className="text-xs" style={{ fontFamily: 'DM Mono, monospace', color: '#C8BFB2' }}>{hint}</p>}
              <p className="text-xs" style={{ fontFamily: 'DM Mono, monospace', color: '#DDD5C8' }}>Max 200 MB</p>
            </div>
          </>
        )}

        <input
          ref={inputRef}
          type="file"
          accept={accept}
          className="hidden"
          onChange={(e) => onFile(e.target.files?.[0] || null)}
        />
      </div>
    </div>
  )
}

function parseCsvHeaders(file) {
  return new Promise((resolve) => {
    const reader = new FileReader()
    reader.onload = (e) => {
      const firstLine = e.target.result.split('\n')[0]
      const headers = firstLine.split(',').map(h => h.trim().replace(/^"|"$/g, ''))
      resolve(headers)
    }
    reader.readAsText(file.slice(0, 2048))
  })
}

function ColumnPicker({ headers, config, onChange, color }) {
  return (
    <div className="mt-5 p-4 border" style={{ borderColor: `${color}30`, borderRadius: '3px', background: `${color}05` }}>
      <p className="text-xs mb-1" style={{ fontFamily: 'DM Mono, monospace', color: '#9C8E82', letterSpacing: '0.05em' }}>
        MAP YOUR COLUMNS
      </p>
      <p className="text-xs mb-3" style={{ fontFamily: 'DM Mono, monospace', color: '#C8BFB2' }}>
        Tell us which columns to analyse — we handle all encoding automatically.
      </p>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-xs mb-1" style={{ fontFamily: 'DM Mono, monospace', color: '#7A6E64' }}>
            Protected attribute column <span style={{ color }}>*</span>
          </label>
          <select
            value={config.protected_col}
            onChange={e => onChange({ ...config, protected_col: e.target.value })}
            className="w-full text-xs px-2 py-1.5 border"
            style={{ fontFamily: 'DM Mono, monospace', borderColor: '#DDD5C8', borderRadius: '2px', background: '#FDFAF7' }}
          >
            <option value="">— select column —</option>
            {headers.map(h => <option key={h} value={h}>{h}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-xs mb-1" style={{ fontFamily: 'DM Mono, monospace', color: '#7A6E64' }}>
            Outcome / decision column <span style={{ color }}>*</span>
          </label>
          <select
            value={config.label_col}
            onChange={e => onChange({ ...config, label_col: e.target.value })}
            className="w-full text-xs px-2 py-1.5 border"
            style={{ fontFamily: 'DM Mono, monospace', borderColor: '#DDD5C8', borderRadius: '2px', background: '#FDFAF7' }}
          >
            <option value="">— select column —</option>
            {headers.map(h => <option key={h} value={h}>{h}</option>)}
          </select>
        </div>
      </div>
      <p className="text-xs mt-3" style={{ fontFamily: 'DM Mono, monospace', color: '#C8BFB2' }}>
        Protected attribute = the demographic group to test (e.g. sex, race, age). Outcome = the model's decision (e.g. hired, approved).
      </p>
    </div>
  )
}

export default function UploadPage() {
  const { domain }  = useParams()
  const navigate    = useNavigate()
  const { config }  = useDomainConfig(domain)
  const meta        = config ?? FALLBACK_META[domain] ?? FALLBACK_META.job
  const color       = meta.chart_color

  const [modelFile,    setModelFile]    = useState(null)
  const [datasetFile,  setDatasetFile]  = useState(null)
  const [csvHeaders,   setCsvHeaders]   = useState(null)
  const [columnConfig, setColumnConfig] = useState({ protected_col: '', label_col: '', privileged_value: 1, unprivileged_value: 0 })
  const [loading,      setLoading]      = useState(false)
  const [error,        setError]        = useState(null)

  const handleDatasetFile = async (file) => {
    setDatasetFile(file)
    if (file) {
      const headers = await parseCsvHeaders(file)
      setCsvHeaders(headers)
      setColumnConfig({ protected_col: '', label_col: '', privileged_value: 1, unprivileged_value: 0 })
    } else {
      setCsvHeaders(null)
    }
  }

  const needsColumnPicker = !!datasetFile && !!csvHeaders
  const columnPickerComplete = !needsColumnPicker || (columnConfig.protected_col && columnConfig.label_col)
  const canSubmit = !!modelFile && !loading && columnPickerComplete

  const handleSubmit = async () => {
    if (!canSubmit) return
    setLoading(true)
    setError(null)

    const formData = new FormData()
    formData.append('model_file', modelFile)
    formData.append('domain', domain)
    if (datasetFile) {
      formData.append('dataset_file', datasetFile)
      formData.append('protected_col', columnConfig.protected_col)
      formData.append('label_col', columnConfig.label_col)
    }

    try {
      const { data } = await axios.post('/api/v1/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      navigate(`/dashboard/${data.file_id}?domain=${domain}`)
    } catch (err) {
      setError(err.response?.data?.detail ?? 'Upload failed. Please try again.')
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen" style={{ background: '#F5F0E7' }}>
      <NavBar domain={domain} backTo="/" />

      <main className="max-w-3xl mx-auto px-6 py-12">
        <div className="anim-0">

          {/* Step indicator */}
          <p className="section-num mb-3">STEP 02 OF 03</p>
          <h2 className="text-3xl font-bold mb-3" style={{ fontFamily: 'Libre Baskerville, Georgia, serif', color: '#1A1410' }}>
            Upload your model
          </h2>
          <p className="text-sm mb-2 leading-relaxed" style={{ fontFamily: 'DM Mono, monospace', color: '#7A6E64' }}>
            We need your trained model file to check for bias. Adding a dataset is optional — if you skip it, we use a sample dataset to demonstrate how the tool works.
          </p>

          {/* Law badge */}
          <div className="flex items-center gap-2 mb-8">
            <span className="text-xs" style={{ fontFamily: 'DM Mono, monospace', color: '#9C8E82' }}>
              Checking against:
            </span>
            <span
              className="text-xs px-2 py-0.5"
              style={{
                fontFamily: 'DM Mono, monospace',
                background: `${color}0F`,
                color,
                border: `1px solid ${color}25`,
                borderRadius: '2px',
              }}
            >
              {meta.regulation || (domain === 'job' ? 'Employment Law' : 'Lending Law')}
            </span>
          </div>

          {/* Card */}
          <div className="card p-8">

            {/* Drop zones */}
            <div className="flex flex-col sm:flex-row gap-5 mb-8">
              <DropZone
                label="Trained model file"
                hint=".pkl  .h5  .pt  .pth  .json  .ubj"
                accept={MODEL_ACCEPT}
                file={modelFile}
                onFile={setModelFile}
                required
                color={color}
              />
              <DropZone
                label="Your dataset"
                hint="CSV file — columns must be numeric"
                accept=".csv"
                file={datasetFile}
                onFile={handleDatasetFile}
                optional
                color={color}
              />
            </div>

            {/* Column picker — shown when CSV is uploaded */}
            {needsColumnPicker && (
              <ColumnPicker
                headers={csvHeaders}
                config={columnConfig}
                onChange={setColumnConfig}
                color={color}
              />
            )}

            {/* What happens next */}
            <div className="mb-8 p-4" style={{ background: '#F5F0E7', borderRadius: '2px' }}>
              <p className="text-xs mb-2" style={{ fontFamily: 'DM Mono, monospace', color: '#9C8E82', letterSpacing: '0.05em' }}>
                WHAT HAPPENS AFTER YOU SUBMIT
              </p>
              {[
                'We load your model and run it against the dataset',
                'We measure whether it treats men and women differently',
                'We identify which features are causing unfairness',
                'We give you a plain-English summary of the findings',
              ].map((step, i) => (
                <div key={i} className="flex items-start gap-2.5 mt-2">
                  <span className="text-xs mt-0.5 flex-shrink-0" style={{ fontFamily: 'DM Mono, monospace', color: '#C8BFB2' }}>
                    {String(i + 1).padStart(2, '0')}
                  </span>
                  <p className="text-xs" style={{ fontFamily: 'DM Mono, monospace', color: '#7A6E64' }}>{step}</p>
                </div>
              ))}
            </div>

            {/* Error */}
            {error && (
              <div className="mb-6 px-4 py-3 text-sm" style={{ background: 'rgba(185,28,28,0.06)', border: '1px solid rgba(185,28,28,0.2)', borderRadius: '2px', fontFamily: 'DM Mono, monospace', color: '#B91C1C' }}>
                {error}
              </div>
            )}

            {/* Submit */}
            <button
              onClick={handleSubmit}
              disabled={!canSubmit}
              className="w-full py-3.5 text-sm font-medium transition-all duration-150 flex items-center justify-center gap-2.5"
              style={{
                fontFamily:    'DM Mono, monospace',
                background:    canSubmit ? color : '#EDE5D8',
                color:         canSubmit ? '#fff' : '#C8BFB2',
                cursor:        canSubmit ? 'pointer' : 'not-allowed',
                borderRadius:  '3px',
                border:        'none',
              }}
            >
              {loading ? (
                <>
                  <svg className="w-4 h-4 spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <circle cx="12" cy="12" r="10" strokeOpacity="0.3" />
                    <path d="M12 2a10 10 0 0 1 10 10" strokeLinecap="round" />
                  </svg>
                  Uploading…
                </>
              ) : (
                <>
                  Run the bias check
                  <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" className="w-3.5 h-3.5">
                    <path d="M3 8h10M9 4l4 4-4 4" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </>
              )}
            </button>
          </div>
        </div>
      </main>
    </div>
  )
}

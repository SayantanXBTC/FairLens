import { useState, useRef, useEffect } from 'react'
import axios from 'axios'

const EXAMPLES = {
  job: [
    'Which group is most disadvantaged by this model?',
    'What is our legal risk if we deploy this model today?',
    'How do I explain the disparate impact score to our HR team?',
    'Which feature should we look at first to reduce bias?',
    'What does the opportunity gap number actually mean?',
  ],
  loan: [
    'What does the disparate impact score mean for our applicants?',
    'Which borrower group is most affected by this model?',
    'What enforcement risk does this score imply?',
    'Which feature is causing the most unfair decisions?',
    'What should we fix first to make the model fairer?',
  ],
}

function Message({ role, content, color }) {
  const isUser = role === 'user'
  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
      <div
        className="max-w-[85%] px-4 py-3 text-sm leading-relaxed whitespace-pre-line"
        style={{
          fontFamily:   'DM Mono, monospace',
          borderRadius: '3px',
          ...(isUser
            ? { background: `${color}10`, color: '#1A1410', border: `1px solid ${color}30` }
            : { background: '#FDFAF7', color: '#4A3F35', border: '1px solid #EDE5D8' }),
        }}
      >
        {content}
      </div>
    </div>
  )
}

function TypingIndicator() {
  return (
    <div className="flex justify-start">
      <div
        className="px-4 py-3 flex items-center gap-1.5"
        style={{ background: '#FDFAF7', border: '1px solid #EDE5D8', borderRadius: '3px' }}
      >
        {[0, 150, 300].map((delay) => (
          <span
            key={delay}
            className="w-1.5 h-1.5 rounded-full"
            style={{
              background: '#C8BFB2',
              animation: 'bounce-dot 1.2s ease infinite',
              animationDelay: `${delay}ms`,
            }}
          />
        ))}
      </div>
    </div>
  )
}

export default function ChatPanel({ auditId, domain, color }) {
  const [messages, setMessages] = useState([])
  const [input,    setInput]    = useState('')
  const [loading,  setLoading]  = useState(false)
  const [error,    setError]    = useState(null)
  const bottomRef  = useRef(null)

  const examples    = EXAMPLES[domain] ?? EXAMPLES.job
  const showExamples = messages.length === 0

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  async function send(text) {
    const msg = text.trim()
    if (!msg || loading) return
    setInput('')
    setError(null)

    const optimisticUser = { role: 'user', content: msg }
    setMessages((prev) => [...prev, optimisticUser])
    setLoading(true)

    try {
      const { data } = await axios.post('/api/v1/chat', {
        audit_id: auditId,
        domain,
        message:  msg,
        history:  messages,
      })
      setMessages(data.history)
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not get a response. Try again.')
      setMessages((prev) => prev.slice(0, -1))
    } finally {
      setLoading(false)
    }
  }

  function handleKey(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      send(input)
    }
  }

  return (
    <div className="card overflow-hidden">

      {/* Header */}
      <div
        className="px-6 py-4 flex items-center gap-3"
        style={{ borderBottom: '1px solid #EDE5D8' }}
      >
        <div
          className="w-7 h-7 flex items-center justify-center flex-shrink-0"
          style={{
            background:   `${color}0F`,
            border:       `1px solid ${color}25`,
            borderRadius: '2px',
          }}
        >
          <svg viewBox="0 0 16 16" fill="none" stroke={color} strokeWidth="1.5" className="w-3.5 h-3.5">
            <path d="M2 3h12v9H9l-3 3v-3H2z" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </div>
        <div>
          <h3 className="text-sm font-medium" style={{ fontFamily: 'Libre Baskerville, Georgia, serif', color: '#1A1410' }}>
            Ask about these results
          </h3>
          <p className="text-xs" style={{ fontFamily: 'DM Mono, monospace', color: '#9C8E82' }}>
            {domain === 'job' ? 'Knows employment law context' : 'Knows lending law context'}
          </p>
        </div>
      </div>

      {/* Messages */}
      <div className="px-6 py-4 space-y-3 min-h-[68px] max-h-80 overflow-y-auto" style={{ background: '#FAF8F4' }}>
        {messages.length === 0 && !loading && (
          <p className="text-xs text-center py-2" style={{ fontFamily: 'DM Mono, monospace', color: '#C8BFB2' }}>
            Pick a question below or type your own.
          </p>
        )}
        {messages.map((msg, i) => (
          <Message key={i} role={msg.role} content={msg.content} color={color} />
        ))}
        {loading && <TypingIndicator />}
        {error && (
          <p className="text-xs text-center" style={{ fontFamily: 'DM Mono, monospace', color: '#B91C1C' }}>{error}</p>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Example questions */}
      {showExamples && (
        <div className="px-6 pb-4" style={{ borderTop: '1px solid #EDE5D8', background: '#FAF8F4' }}>
          <p className="text-xs mt-3 mb-2" style={{ fontFamily: 'DM Mono, monospace', color: '#C8BFB2', letterSpacing: '0.05em' }}>
            SUGGESTED QUESTIONS
          </p>
          <div className="flex flex-col gap-1.5">
            {examples.map((q) => (
              <button
                key={q}
                onClick={() => send(q)}
                disabled={loading}
                className="text-left text-xs px-3 py-2 transition-all duration-100 disabled:opacity-40"
                style={{
                  fontFamily:   'DM Mono, monospace',
                  background:   '#FDFAF7',
                  color:        '#7A6E64',
                  border:       '1px solid #DDD5C8',
                  borderRadius: '2px',
                }}
                onMouseEnter={(e) => { e.currentTarget.style.borderColor = `${color}50`; e.currentTarget.style.color = color }}
                onMouseLeave={(e) => { e.currentTarget.style.borderColor = '#DDD5C8'; e.currentTarget.style.color = '#7A6E64' }}
              >
                {q}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Input bar */}
      <div
        className="px-4 py-3 flex items-center gap-2"
        style={{ borderTop: '1px solid #EDE5D8', background: '#FDFAF7' }}
      >
        <input
          className="flex-1 bg-transparent text-sm outline-none placeholder-gray-300"
          style={{ fontFamily: 'DM Mono, monospace', color: '#1A1410' }}
          placeholder="Type your question…"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKey}
          disabled={loading}
        />
        <button
          onClick={() => send(input)}
          disabled={!input.trim() || loading}
          className="flex-shrink-0 w-8 h-8 flex items-center justify-center transition-all duration-100 disabled:opacity-30"
          style={{
            background:   input.trim() && !loading ? color : '#EDE5D8',
            borderRadius: '2px',
            border:       'none',
          }}
          aria-label="Send"
        >
          <svg viewBox="0 0 16 16" fill="none" stroke="white" strokeWidth="1.5" className="w-3.5 h-3.5">
            <path d="M14 8H2M9 3l5 5-5 5" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </button>
      </div>
    </div>
  )
}

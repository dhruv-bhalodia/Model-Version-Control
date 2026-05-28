import { useState, useRef, useEffect } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'

const SUGGESTIONS = [
  'Which version had the best F1 score?',
  'What changed between the last two versions?',
  'Were there any rollbacks and why?',
  'Which dataset was used for the latest version?',
  'Which version had the worst accuracy?',
]

export default function QueryPage() {
  const { project } = useParams()
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function send(question) {
    const q = question ?? input.trim()
    if (!q || loading) return
    setInput('')
    setMessages(prev => [...prev, { role: 'user', text: q }])
    setLoading(true)
    try {
      const res = await api.query.ask(project, q)
      setMessages(prev => [
        ...prev,
        { role: 'assistant', text: res.answer, fallback: res.fallback },
      ])
    } catch (e) {
      setMessages(prev => [...prev, { role: 'error', text: e.message }])
    } finally {
      setLoading(false)
    }
  }

  function handleKey(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      send()
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 56px)' }}>
      {/* Breadcrumb */}
      <div style={{ marginBottom: 12, fontSize: 13, color: 'var(--text-muted)', flexShrink: 0 }}>
        <Link to="/">Projects</Link>
        <span style={{ margin: '0 6px' }}>/</span>
        <Link to={`/projects/${project}`}>{project}</Link>
        <span style={{ margin: '0 6px' }}>/</span>
        <span>Ask AI</span>
      </div>

      {/* Chat area */}
      <div style={{
        flex: 1,
        overflowY: 'auto',
        display: 'flex',
        flexDirection: 'column',
        gap: 16,
        paddingBottom: 16,
      }}>
        {messages.length === 0 && (
          <div style={{ margin: 'auto', textAlign: 'center', color: 'var(--text-muted)', maxWidth: 480 }}>
            <div style={{ fontSize: 32, marginBottom: 12 }}>✦</div>
            <div style={{ fontSize: 16, fontWeight: 600, color: 'var(--text)', marginBottom: 8 }}>
              Ask anything about <span style={{ color: 'var(--blue)' }}>{project}</span>
            </div>
            <div style={{ fontSize: 13, marginBottom: 24 }}>
              Powered by Gemini 2.5 Flash — answers are grounded in your version history.
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {SUGGESTIONS.map(s => (
                <button key={s} onClick={() => send(s)} style={{
                  textAlign: 'left',
                  padding: '8px 14px',
                  fontSize: 13,
                  color: 'var(--text)',
                  background: 'var(--bg2)',
                }}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, i) => (
          <Message key={i} msg={msg} />
        ))}

        {loading && (
          <div style={{ display: 'flex', gap: 10, alignItems: 'flex-start' }}>
            <Avatar role="assistant" />
            <div className="card" style={{ padding: '10px 14px', color: 'var(--text-muted)', fontSize: 13 }}>
              Thinking…
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div style={{
        flexShrink: 0,
        borderTop: '1px solid var(--border)',
        paddingTop: 12,
        display: 'flex',
        gap: 8,
      }}>
        <textarea
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={handleKey}
          placeholder="Ask a question about your model versions… (Enter to send)"
          rows={2}
          disabled={loading}
          style={{
            flex: 1,
            resize: 'none',
            fontFamily: 'inherit',
            lineHeight: 1.5,
            background: 'var(--bg)',
            border: '1px solid var(--border)',
            borderRadius: 6,
            color: 'var(--text)',
            padding: '8px 12px',
            fontSize: 14,
          }}
        />
        <button
          className="primary"
          onClick={() => send()}
          disabled={loading || !input.trim()}
          style={{ alignSelf: 'flex-end', padding: '8px 18px' }}
        >
          Send
        </button>
      </div>
    </div>
  )
}

function Message({ msg }) {
  if (msg.role === 'user') {
    return (
      <div style={{ display: 'flex', gap: 10, alignItems: 'flex-start', flexDirection: 'row-reverse' }}>
        <Avatar role="user" />
        <div style={{
          background: 'var(--blue)',
          color: '#000',
          borderRadius: 6,
          padding: '10px 14px',
          fontSize: 14,
          maxWidth: '70%',
          whiteSpace: 'pre-wrap',
          fontWeight: 500,
        }}>
          {msg.text}
        </div>
      </div>
    )
  }

  if (msg.role === 'error') {
    return (
      <div style={{ display: 'flex', gap: 10, alignItems: 'flex-start' }}>
        <Avatar role="assistant" />
        <div className="card" style={{ padding: '10px 14px', color: 'var(--red)', fontSize: 13, maxWidth: '80%' }}>
          Error: {msg.text}
        </div>
      </div>
    )
  }

  return (
    <div style={{ display: 'flex', gap: 10, alignItems: 'flex-start' }}>
      <Avatar role="assistant" />
      <div style={{ maxWidth: '80%' }}>
        <div className="card" style={{ padding: '10px 14px', fontSize: 14, whiteSpace: 'pre-wrap', lineHeight: 1.6 }}>
          {msg.text}
        </div>
        {msg.fallback && (
          <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 4 }}>
            ⚠ No LLM key configured — keyword search used
          </div>
        )}
      </div>
    </div>
  )
}

function Avatar({ role }) {
  const isUser = role === 'user'
  return (
    <div style={{
      width: 28,
      height: 28,
      borderRadius: '50%',
      background: isUser ? 'var(--blue)' : 'var(--bg3)',
      border: '1px solid var(--border)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      fontSize: 12,
      fontWeight: 700,
      color: isUser ? '#000' : 'var(--purple)',
      flexShrink: 0,
    }}>
      {isUser ? 'U' : '✦'}
    </div>
  )
}

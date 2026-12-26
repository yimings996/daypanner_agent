import { useState, useRef, useEffect } from 'react'
import ReactMarkdown from 'react-markdown'

const API = '/api'

export default function Chat({ onTasksChanged }) {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content: "Hi! I'm your AI planner. Tell me what you need to get done today and I'll help you fit it all in.",
    },
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [proposals, setProposals] = useState({})
  async function confirmProposal(id) {
    setLoading(true)
    let content = 'Could not verify the change. Check Google Calendar before retrying.'
    try {
      const res = await fetch(`${API}/calendar/confirm/${id}`, { method: 'POST' })
      const result = await res.json()
      content = res.ok ? 'Calendar updated.' : (result.detail || content)
      if (res.ok) onTasksChanged()
    } catch {
      // A lost response does not tell us whether Google accepted the write.
    } finally {
      setProposals(({ [id]: removed, ...rest }) => rest)
      const message = { role: 'assistant', content }
      setMessages(prev => [...prev, message])
      setHistory(prev => [...prev, message])
      setLoading(false)
    }
  }

  const [history, setHistory] = useState([])
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const send = async () => {
    const msg = input.trim()
    if (!msg || loading) return

    const userMsg = { role: 'user', content: msg }
    setMessages((prev) => [...prev, userMsg])
    setInput('')
    setLoading(true)

    try {
      const res = await fetch(`${API}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: msg, history }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error('Chat failed')
      setProposals(data.proposals || {})
      const assistantMsg = { role: 'assistant', content: data.message }
      setMessages((prev) => [...prev, assistantMsg])

      // Update history for next turn (convert to API format)
      setHistory((prev) => [
        ...prev,
        { role: 'user', content: msg },
        { role: 'assistant', content: data.message },
      ])

      // Refresh task list if agent touched tasks
      if (data.tool_calls_made?.includes('manage_tasks')) {
        onTasksChanged?.()
      }
    } catch (e) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: 'Sorry, something went wrong. Please try again.' },
      ])
    } finally {
      setLoading(false)
    }
  }

  const clearHistory = async () => {
    setProposals({})
    await fetch(`${API}/chat/history`, { method: 'DELETE' })
    setHistory([])
    setMessages([
      {
        role: 'assistant',
        content: "Hi! I'm your AI planner. Tell me what you need to get done today and I'll help you fit it all in.",
      },
    ])
  }

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200">
        <h2 className="font-semibold text-gray-700">Chat</h2>
        <button
          onClick={clearHistory}
          className="text-xs text-gray-400 hover:text-red-400 transition-colors"
        >
          Clear history
        </button>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.map((m, i) => (
          <div key={i} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div
              className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                m.role === 'user'
                  ? 'bg-blue-600 text-white rounded-br-sm'
                  : 'bg-gray-100 text-gray-800 rounded-bl-sm'
              }`}
            >
              {m.role === 'assistant' ? (
                <ReactMarkdown
                  components={{
                    ul: ({ children }) => <ul className="list-disc list-inside space-y-1">{children}</ul>,
                    ol: ({ children }) => <ol className="list-decimal list-inside space-y-1">{children}</ol>,
                    strong: ({ children }) => <strong className="font-semibold">{children}</strong>,
                  }}
                >
                  {m.content}
                </ReactMarkdown>
              ) : (
                m.content
              )}
            </div>
          </div>
        ))}
        {Object.entries(proposals).map(([id, item]) => (
          <div key={id} className="rounded-lg border p-3 text-sm break-words">
            <strong>{item.event_id ? 'Delete event ' + item.event_id : item.title}</strong>
            {item.start_time && <p>{item.start_time} – {item.end_time}</p>}
            <p>{item.location} {item.description}</p>
            <button disabled={loading} onClick={() => confirmProposal(id)}
              className="mt-2 rounded bg-blue-600 px-3 py-2 text-white disabled:opacity-50">
              {item.event_id ? 'Confirm deletion' : 'Add to calendar'}
            </button>
          </div>
        ))}
        {loading && (
          <div className="flex justify-start">
            <div className="bg-gray-100 rounded-2xl rounded-bl-sm px-4 py-3">
              <span className="flex space-x-1">
                <span className="w-2 h-2 bg-gray-400 rounded-full animate-bounce [animation-delay:0ms]" />
                <span className="w-2 h-2 bg-gray-400 rounded-full animate-bounce [animation-delay:150ms]" />
                <span className="w-2 h-2 bg-gray-400 rounded-full animate-bounce [animation-delay:300ms]" />
              </span>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="px-4 py-3 border-t border-gray-200">
        <div className="flex gap-2">
          <input
            className="flex-1 rounded-xl border border-gray-300 px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            placeholder="What do you need to get done today?"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && send()}
            disabled={loading}
          />
          <button
            onClick={send}
            disabled={loading || !input.trim()}
            className="bg-blue-600 hover:bg-blue-700 disabled:opacity-40 text-white rounded-xl px-4 py-2 text-sm font-medium transition-colors"
          >
            Send
          </button>
        </div>
      </div>
    </div>
  )
}

import { useEffect, useState } from 'react'

const API = '/api'
const PRIORITY_COLOR = { high: 'text-red-500', medium: 'text-yellow-500', low: 'text-green-500' }
const CATEGORY_EMOJI = {
  study: '📚', errand: '🛍️', exercise: '🏃', social: '💬', work: '💼',
}

export default function TaskList({ refreshTrigger }) {
  const [tasks, setTasks] = useState([])
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({ title: '', priority: 'medium', category: '', estimated_minutes: '', deadline: '' })

  const load = async () => {
    const res = await fetch(`${API}/tasks`)
    setTasks(await res.json())
  }

  useEffect(() => { load() }, [refreshTrigger])

  const complete = async (id) => {
    await fetch(`${API}/tasks/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ completed: true }),
    })
    load()
  }

  const del = async (id) => {
    await fetch(`${API}/tasks/${id}`, { method: 'DELETE' })
    load()
  }

  const submit = async (e) => {
    e.preventDefault()
    const body = { ...form }
    if (!body.estimated_minutes) delete body.estimated_minutes
    if (!body.category) delete body.category
    if (!body.deadline) delete body.deadline
    await fetch(`${API}/tasks`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    setForm({ title: '', priority: 'medium', category: '', estimated_minutes: '', deadline: '' })
    setShowForm(false)
    load()
  }

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200">
        <h2 className="font-semibold text-gray-700">Tasks</h2>
        <button
          onClick={() => setShowForm(!showForm)}
          className="text-xs bg-blue-600 text-white rounded-lg px-3 py-1 hover:bg-blue-700 transition-colors"
        >
          {showForm ? 'Cancel' : '+ Add'}
        </button>
      </div>

      {showForm && (
        <form onSubmit={submit} className="px-4 py-3 border-b border-gray-100 space-y-2 bg-gray-50">
          <input
            required
            className="w-full border border-gray-300 rounded-lg px-3 py-1.5 text-sm"
            placeholder="Task title"
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
          />
          <div className="flex gap-2">
            <select
              className="flex-1 border border-gray-300 rounded-lg px-2 py-1.5 text-sm"
              value={form.priority}
              onChange={(e) => setForm({ ...form, priority: e.target.value })}
            >
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
            <select
              className="flex-1 border border-gray-300 rounded-lg px-2 py-1.5 text-sm"
              value={form.category}
              onChange={(e) => setForm({ ...form, category: e.target.value })}
            >
              <option value="">Category</option>
              <option value="study">Study</option>
              <option value="errand">Errand</option>
              <option value="exercise">Exercise</option>
              <option value="social">Social</option>
              <option value="work">Work</option>
            </select>
          </div>
          <div className="flex gap-2">
            <input
              type="number"
              className="flex-1 border border-gray-300 rounded-lg px-3 py-1.5 text-sm"
              placeholder="Est. minutes"
              value={form.estimated_minutes}
              onChange={(e) => setForm({ ...form, estimated_minutes: e.target.value })}
            />
            <input
              type="date"
              className="flex-1 border border-gray-300 rounded-lg px-3 py-1.5 text-sm"
              value={form.deadline}
              onChange={(e) => setForm({ ...form, deadline: e.target.value })}
            />
          </div>
          <button
            type="submit"
            className="w-full bg-blue-600 text-white rounded-lg py-1.5 text-sm font-medium hover:bg-blue-700"
          >
            Add Task
          </button>
        </form>
      )}

      <div className="flex-1 overflow-y-auto divide-y divide-gray-100">
        {tasks.length === 0 && (
          <p className="text-sm text-gray-400 text-center py-8">No tasks yet. Add one or ask the agent!</p>
        )}
        {tasks.map((t) => (
          <div key={t.id} className="flex items-start gap-3 px-4 py-3 hover:bg-gray-50 group">
            <button
              onClick={() => complete(t.id)}
              className="mt-0.5 w-4 h-4 rounded-full border-2 border-gray-300 hover:border-blue-500 flex-shrink-0 transition-colors"
            />
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-gray-800 truncate">
                {CATEGORY_EMOJI[t.category] || '•'} {t.title}
              </p>
              <div className="flex items-center gap-2 mt-0.5">
                <span className={`text-xs font-medium ${PRIORITY_COLOR[t.priority]}`}>{t.priority}</span>
                {t.estimated_minutes && (
                  <span className="text-xs text-gray-400">{t.estimated_minutes}min</span>
                )}
                {t.deadline && (
                  <span className="text-xs text-gray-400">by {t.deadline}</span>
                )}
              </div>
            </div>
            <button
              onClick={() => del(t.id)}
              className="opacity-0 group-hover:opacity-100 text-gray-300 hover:text-red-400 text-xs transition-opacity"
            >
              ✕
            </button>
          </div>
        ))}
      </div>
    </div>
  )
}

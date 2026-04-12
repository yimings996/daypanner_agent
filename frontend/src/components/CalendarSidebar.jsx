import { useEffect, useState } from 'react'

const API = '/api'

function fmt(iso) {
  try {
    return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  } catch {
    return iso
  }
}

export default function CalendarSidebar({ isAuthed, onAuthClick }) {
  const [events, setEvents] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const today = new Date()
  const todayStr = today.toLocaleDateString([], { weekday: 'long', month: 'short', day: 'numeric' })

  const load = async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await fetch(`${API}/calendar/today`)
      const data = await res.json()
      if (data.error) {
        setError(data.error)
      } else {
        setEvents(data.events || [])
      }
    } catch {
      setError('Could not load calendar')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (isAuthed) load()
  }, [isAuthed])

  return (
    <div className="flex flex-col h-full">
      <div className="px-4 py-3 border-b border-gray-200">
        <h2 className="font-semibold text-gray-700">Today</h2>
        <p className="text-xs text-gray-400 mt-0.5">{todayStr}</p>
      </div>

      {!isAuthed ? (
        <div className="flex-1 flex flex-col items-center justify-center p-6 text-center gap-3">
          <div className="text-4xl">📅</div>
          <p className="text-sm text-gray-500">Connect Google Calendar to see your schedule</p>
          <button
            onClick={onAuthClick}
            className="bg-blue-600 text-white text-sm rounded-lg px-4 py-2 hover:bg-blue-700 transition-colors"
          >
            Connect Calendar
          </button>
        </div>
      ) : (
        <div className="flex-1 overflow-y-auto">
          {loading && (
            <p className="text-xs text-gray-400 text-center py-6">Loading...</p>
          )}
          {error && (
            <p className="text-xs text-red-400 text-center py-6 px-4">{error}</p>
          )}
          {!loading && !error && events.length === 0 && (
            <p className="text-sm text-gray-400 text-center py-8 px-4">Nothing scheduled today</p>
          )}
          {!loading && events.length > 0 && (
            <div className="divide-y divide-gray-100">
              {events.map((e) => (
                <div key={e.id} className="px-4 py-3">
                  <div className="flex items-center gap-2">
                    <div className="w-1.5 h-1.5 rounded-full bg-blue-500 flex-shrink-0" />
                    <p className="text-sm font-medium text-gray-800 truncate">{e.title}</p>
                  </div>
                  <p className="text-xs text-gray-400 mt-0.5 ml-3.5">
                    {fmt(e.start)} – {fmt(e.end)}
                  </p>
                  {e.location && (
                    <p className="text-xs text-gray-400 ml-3.5 truncate">📍 {e.location}</p>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

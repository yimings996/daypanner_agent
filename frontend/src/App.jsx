import loadDay from './loadDay'
import Demo from './Demo'
import { useState, useCallback, useEffect } from 'react'
import Chat from './components/Chat'
import TaskList from './components/TaskList'
import CalendarSidebar from './components/CalendarSidebar'

export default function App() {
  const [demo, setDemo] = useState(null)
  const [isAuthed, setIsAuthed] = useState(
    new URLSearchParams(window.location.search).get('auth') === 'success'
  )
  const [taskRefreshKey, setTaskRefreshKey] = useState(0)

  useEffect(() => {
    fetch('/api/auth/status').then(r => r.json()).then(data => {
      setIsAuthed(data.authenticated)
      const query = new URLSearchParams(window.location.search)
      setDemo(query.has('demo') || (data.demo && !data.authenticated && !query.has('live')))
    }).catch(() => setDemo(true))
  }, [])

  const handleAuthClick = () => {
    window.location.href = '/api/auth/login'
  }

  //increment key to trigger TaskList to re-fetch after the agent creates/completes tasks
  const handleTasksChanged = useCallback(() => {
    setTaskRefreshKey((k) => k + 1)
  }, [])

  if (demo === null) return null
  if (demo) return <Demo loadDay={loadDay} />

  return (
    <div className="flex h-screen bg-white text-gray-900 font-sans">
      {/* left sidebar - calendar */}
      <div className="w-64 border-r border-gray-200 flex flex-col flex-shrink-0">
        <div className="px-4 py-4 border-b border-gray-200">
          <h1 className="text-lg font-semibold tracking-tight">AI Planner</h1>
          <a href="?demo=1" className="text-sm text-teal-700 underline">Try mock demo</a>
        </div>
        <div className="flex-1 overflow-hidden">
          <CalendarSidebar key={taskRefreshKey} isAuthed={isAuthed} onAuthClick={handleAuthClick} />
        </div>
      </div>

      {/* center - chat */}
      <div className="flex-1 flex flex-col min-w-0">
        <Chat onTasksChanged={handleTasksChanged} />
      </div>

      {/* right sidebar - tasks */}
      <div className="w-72 border-l border-gray-200 flex flex-col flex-shrink-0">
        <TaskList refreshTrigger={taskRefreshKey} />
      </div>
    </div>
  )
}

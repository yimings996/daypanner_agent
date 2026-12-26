import { useEffect, useState } from 'react'

const labels = { study: 'Calendar conflict', run: 'Travel buffer', report: 'Deadline' }
const time = iso => iso.slice(11, 16)

export default function Demo({ samples, loadDay, showcase }) {
  const [day, setDay] = useState(null)
  const [confirmed, setConfirmed] = useState([])
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  async function plan(ids, preview, message = '') {
    setBusy(true)
    setError('')
    try {
      let data
      if (samples) {
        data = samples[[...ids, preview || ''].join(',')]
        if (!data) throw new Error('Reset the day to try again.')
      } else {
        data = await loadDay(ids, preview)
      }
      setConfirmed(ids)
      setDay(data)
      setNotice(message)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => { plan([], 'study') }, [])
  const slot = day?.proposal
  const task = day?.tasks.find(t => t.key === slot?.key)

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b bg-white">
        <div className="mx-auto flex max-w-5xl items-center gap-3 px-5 py-5">
          <strong>Day Planner</strong>
          <span className="rounded-full bg-teal-100 px-3 py-1 text-xs font-semibold text-teal-900">Mock demo</span>
          <a href={samples || showcase ? 'https://github.com/yimings996/daypanner_agent' : '?live=1'}
            className="ml-auto text-sm underline">{samples || showcase ? 'View code' : 'My workspace'}</a>
        </div>
      </header>
      <div className="mx-auto max-w-5xl px-5 py-10">
        <div className="flex items-center justify-between gap-4">
          <h1 className="text-3xl font-semibold tracking-tight">Plan a sample day</h1>
          <button disabled={busy} onClick={() => plan([], 'study')} className="text-sm font-semibold text-teal-800">Reset day</button>
        </div>
        <p className="mt-2 text-sm text-slate-600">Try a scheduling constraint. All data is simulated. Changes disappear on refresh.</p>
        {error && <p role="alert" className="mt-4 text-red-700">{error}</p>}
        {!day && busy && <p>Loading sample day…</p>}
        {day && <div className="mt-8 grid gap-6 md:grid-cols-2">
          <section>
            <h2 className="mb-3 font-semibold">Choose a task</h2>
            {day.tasks.map(t => (
              <button key={t.key} disabled={busy || confirmed.includes(t.key)}
                onClick={() => plan(confirmed, t.key)} aria-pressed={slot?.key === t.key}
                className={'mb-3 w-full rounded-xl border p-4 text-left disabled:opacity-60 ' +
                  (slot?.key === t.key ? 'border-teal-600 bg-teal-50' : 'bg-white hover:border-teal-500')}>
                <span className="block text-xs font-semibold text-teal-800">{confirmed.includes(t.key) ? 'Scheduled' : labels[t.key]}</span>
                <strong className="block my-1">{t.title}</strong>
                <span className="text-sm text-slate-600">{t.requested} · {t.minutes} min · Due {t.deadline}</span>
              </button>
            ))}
            <div aria-live="polite" className="rounded-xl bg-slate-900 p-5 text-white">
              {slot ? <>
                <p className="text-sm text-teal-200">{slot.reason ? 'Rescheduled · ' + slot.reason : 'Available'}</p>
                <p className="my-2 text-2xl font-semibold">{time(slot.start)} – {time(slot.end)}</p>
                <p className="text-sm text-slate-200">{task.key === 'run' && 'Sample forecast is sunny. '}This slot leaves a {task.gap}-minute minimum gap and finishes by {task.deadline}.</p>
                <button disabled={busy} onClick={() => plan([...confirmed, slot.key], null, slot.title + ' added to the sample calendar.')}
                  className="mt-4 rounded-lg bg-teal-300 px-4 py-2 text-sm font-semibold text-slate-900">Confirm sample booking</button>
              </> : <p>{notice} {confirmed.length === day.tasks.length ? 'All tasks scheduled.' : 'Choose another task.'}</p>}
            </div>
          </section>
          <section className="self-start rounded-xl border bg-white p-6">
            <h2 className="font-semibold">Monday, January 4, 2027</h2>
            <p className="mb-4 text-sm text-slate-500">Sample calendar · {confirmed.length} of 3 tasks scheduled</p>
            {day.events.map(e => <div key={e.start} className="flex gap-4 border-t py-5">
              <span className="text-sm tabular-nums text-slate-600">{time(e.start)} – {time(e.end)}</span>
              <strong className={e.key ? 'text-teal-700' : ''}>{e.title}</strong>
            </div>)}
          </section>
        </div>}
      </div>
    </main>
  )
}

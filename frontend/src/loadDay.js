export default async function loadDay(ids, preview) {
  const res = await fetch('/api/demo', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ confirmed: ids, preview }),
  })
  const data = await res.json()
  if (!res.ok) throw new Error(data.detail || 'Could not load sample day.')
  return data
}

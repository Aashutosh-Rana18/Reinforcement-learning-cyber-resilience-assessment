import React, { useEffect, useState } from 'react'
import { request } from '../api'

export default function Records({ token }) {
  const [rows, setRows] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    let active = true
    request('/api/attacks', { token })
      .then(result => { if (active) setRows(result.attacks) })
      .catch(err => { if (active) setError(err.message) })
    return () => { active = false }
  }, [token, revision])

  async function change(id, form) {
    setBusy(true)
    setError('')
    try {
      if (id) await request('/api/attacks/' + id, { method: 'DELETE', token })
      else {
        const target_url = new FormData(form).get('label')
        await request('/api/attacks', { method: 'POST', token, body: { target_url } })
        form.reset()
      }
      setRevision(v => v + 1)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return <>
    <small>PRIVATE WORKSPACE</small>
    <h1>Records</h1>
    <form className="card" onSubmit={event => { event.preventDefault(); change(null, event.currentTarget) }}>
      <label>Record label<input name="label" maxLength={512} required /></label>
      <button disabled={busy}>Save record</button>
    </form>
    {error && <p role="alert">{error}</p>}
    <h2>Latest 50 records</h2>
    {rows?.length === 0 && <p>No records yet</p>}
    {rows?.map(row => <article key={row.id}>
      <span>{row.target_url}</span>
      {row.status === 'stopped' ? <span>Archived</span> :
        <button className="quiet" disabled={busy} onClick={() => change(row.id)}>Archive</button>}
    </article>)}
  </>
}

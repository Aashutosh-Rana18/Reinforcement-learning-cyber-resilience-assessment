import React, { useEffect, useState } from 'react'
import { request } from '../api'

export default function Dashboard({ token }) {
  const [health, setHealth] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    async function refresh() {
      try {
        const result = await request('/health')
        await request('/api/attacks?limit=1', { token })
        if (active) setHealth(result)
      } catch (err) {
        if (active) setError(err.message)
      }
    }
    refresh()
    return () => { active = false }
  }, [token])

  return <>
    <small>LOCAL SERVICE</small>
    <h1>Dashboard</h1>
    {error ? <p role="alert">{error}</p> : !health ? <p>Checking service…</p> :
      <div className="grid">
        {['status', 'mode', 'version'].map(name => <section className="card" key={name}>
          <small>{name.toUpperCase()}</small><h2>{health[name]}</h2>
        </section>)}
      </div>}
    <p>Save and archive private notes in Records. No background scans or measurements run here.</p>
  </>
}

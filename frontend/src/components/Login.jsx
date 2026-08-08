import React, { useState } from 'react'
import { request } from '../api'

export default function Login({ onLogin }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [secret, setSecret] = useState('')
  const [challenge, setChallenge] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    const action = event.nativeEvent.submitter?.value || (challenge ? 'verify-otp' : 'login')
    const body = Object.fromEntries(new FormData(event.currentTarget))
    if (challenge) body.challenge = challenge
    setError('')
    setBusy(true)
    try {
      const result = await request('/api/auth/' + action, { method: 'POST', body })
      if (action === 'register') setSecret(result.totp_secret)
      if (action === 'login') {
        setSecret('')
        setChallenge(result.challenge)
      }
      if (action === 'verify-otp') onLogin(result.token)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return <section className="login card">
    <small>PRIVATE RECORDS</small>
    <h1>{challenge ? 'Verify your identity' : 'Account access'}</h1>
    <form onSubmit={submit} key={challenge}>
      {challenge ? <>
        <label>Authenticator code<input name="otp" inputMode="numeric" pattern="[0-9]{6}" required autoComplete="one-time-code" /></label>
        <button disabled={busy} value="verify-otp">Verify OTP</button>
        <button disabled={busy} className="quiet" type="button" onClick={() => { setError(''); setChallenge('') }}>Back</button>
      </> : <>
        <label>Email<input name="email" value={email} onChange={e => setEmail(e.target.value)} type="email" autoComplete="username" required maxLength={254} /></label>
        <label>Password<input name="password" value={password} onChange={e => setPassword(e.target.value)} type="password" autoComplete="current-password" required minLength={12} maxLength={256} /></label>
        <p>Use 12–256 characters. Registration requires an authenticator app.</p>
        {secret && <aside>Add this setup key to your authenticator before login. It appears only once.
          <code data-testid="secret">{secret}</code>
        </aside>}
        <button disabled={busy} value="login">Login</button>
        <button disabled={busy || !!secret} className="quiet" value="register">Register</button>
      </>}
    </form>
    {error && <p role="alert">{error}</p>}
  </section>
}

import React, { useState } from 'react'
import { BrowserRouter, Routes, Route, Navigate, NavLink } from 'react-router-dom'
import { request } from './api'
import Login from './components/Login'
import Dashboard from './components/Dashboard'
import Records from './components/AttackManager'
import './App.css'

export default function App() {
  const [token, setToken] = useState(sessionStorage.getItem('token'))
  const [notice, setNotice] = useState('')

  function signIn(value) {
    setNotice('')
    sessionStorage.setItem('token', value)
    setToken(value)
  }

  async function logout() {
    try {
      await request('/api/auth/logout', { token, method: 'POST' })
    } catch {
      setNotice('Signed out locally. Server revocation could not be confirmed.')
    }
    sessionStorage.removeItem('token')
    setToken(null)
  }

  return <BrowserRouter>
    <header>
      <div className="brand">CyberResilience</div>
      {token && <>
        <nav><NavLink to="/">Dashboard</NavLink><NavLink to="/attacks">Records</NavLink></nav>
        <button className="quiet" onClick={logout}>Logout</button>
      </>}
    </header>
    <main>
      {notice && <p role="alert">{notice}</p>}
      <Routes>
        <Route path="/login" element={token ? <Navigate replace to="/" /> : <Login onLogin={signIn} />} />
        <Route path="/" element={token ? <Dashboard token={token} /> : <Navigate replace to="/login" />} />
        <Route path="/attacks" element={token ? <Records token={token} /> : <Navigate replace to="/login" />} />
        <Route path="*" element={<Navigate replace to="/" />} />
      </Routes>
    </main>
  </BrowserRouter>
}

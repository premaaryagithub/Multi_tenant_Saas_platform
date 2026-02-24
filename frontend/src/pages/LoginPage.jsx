import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext.jsx'

export function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const { login } = useAuth()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  async function onSubmit(e) {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await login({ email, password })
      const to = location.state?.from || '/dashboard'
      navigate(to)
    } catch (err) {
      setError(err?.response?.data?.detail || 'Login failed')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="container" style={{ maxWidth: 520 }}>
      <div className="card">
        <div className="col">
          <h2 style={{ margin: 0 }}>Login</h2>
          <p className="muted" style={{ marginTop: 0 }}>
            Use your email and password to access your workspace.
          </p>

          {error ? <div className="error">{error}</div> : null}

          <form className="col" onSubmit={onSubmit}>
            <div className="col" style={{ gap: 6 }}>
              <label>Email</label>
              <input className="input" value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <div className="col" style={{ gap: 6 }}>
              <label>Password</label>
              <input
                className="input"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>

            <button className="btn btn-primary" disabled={submitting || !email || !password}>
              {submitting ? 'Signing in...' : 'Sign in'}
            </button>
          </form>

          <div className="muted">
            Don’t have an account? <Link to="/register">Register</Link>
          </div>
        </div>
      </div>
    </div>
  )
}

import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext.jsx'

export function RegisterPage() {
  const navigate = useNavigate()
  const { register } = useAuth()

  const [email, setEmail] = useState('')
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [password, setPassword] = useState('')
  const [password2, setPassword2] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  async function onSubmit(e) {
    e.preventDefault()
    setError('')
    setSubmitting(true)

    try {
      await register({
        email,
        first_name: firstName,
        last_name: lastName,
        password,
        password2,
      })
      navigate('/dashboard')
    } catch (err) {
      const msg =
        err?.response?.data?.detail ||
        err?.response?.data?.email?.[0] ||
        err?.response?.data?.password?.[0] ||
        'Registration failed'
      setError(msg)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="container" style={{ maxWidth: 560 }}>
      <div className="card">
        <div className="col">
          <h2 style={{ margin: 0 }}>Register</h2>
          <p className="muted" style={{ marginTop: 0 }}>
            Create an account. You can join organizations via invitation.
          </p>

          {error ? <div className="error">{error}</div> : null}

          <form className="col" onSubmit={onSubmit}>
            <div className="grid-2">
              <div className="col" style={{ gap: 6 }}>
                <label>First name</label>
                <input className="input" value={firstName} onChange={(e) => setFirstName(e.target.value)} />
              </div>
              <div className="col" style={{ gap: 6 }}>
                <label>Last name</label>
                <input className="input" value={lastName} onChange={(e) => setLastName(e.target.value)} />
              </div>
            </div>

            <div className="col" style={{ gap: 6 }}>
              <label>Email</label>
              <input className="input" value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>

            <div className="grid-2">
              <div className="col" style={{ gap: 6 }}>
                <label>Password</label>
                <input
                  className="input"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </div>
              <div className="col" style={{ gap: 6 }}>
                <label>Confirm password</label>
                <input
                  className="input"
                  type="password"
                  value={password2}
                  onChange={(e) => setPassword2(e.target.value)}
                />
              </div>
            </div>

            <button className="btn btn-primary" disabled={submitting || !email || !password || !password2}>
              {submitting ? 'Creating...' : 'Create account'}
            </button>
          </form>

          <div className="muted">
            Already have an account? <Link to="/login">Login</Link>
          </div>
        </div>
      </div>
    </div>
  )
}

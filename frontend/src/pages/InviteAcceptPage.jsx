import { useMutation } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { acceptInvitation } from '../services/organizations.js'

export function InviteAcceptPage() {
  const { token } = useParams()
  const [done, setDone] = useState(false)

  const mutation = useMutation({
    mutationFn: () => acceptInvitation(token),
  })

  useEffect(() => {
    mutation.mutate(undefined, {
      onSuccess: () => setDone(true),
    })
  }, [])

  return (
    <div className="container" style={{ maxWidth: 720 }}>
      <div className="card">
        <div className="col">
          <h2 style={{ margin: 0 }}>Accept Invitation</h2>

          {mutation.isPending ? <div>Accepting invitation...</div> : null}
          {mutation.isError ? (
            <div className="error">{mutation.error?.response?.data?.detail || 'Failed to accept invitation.'}</div>
          ) : null}

          {done ? (
            <div className="col">
              <div>Invitation accepted.</div>
              <div className="muted">
                Go to <Link to="/dashboard">Dashboard</Link>
              </div>
            </div>
          ) : null}

          <div className="muted">
            If you are not logged in, please <Link to="/login">login</Link> first.
          </div>
        </div>
      </div>
    </div>
  )
}

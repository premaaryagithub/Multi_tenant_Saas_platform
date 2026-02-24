import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext.jsx'
import { useOrg } from '../../context/OrgContext.jsx'
import { useMembership } from '../../hooks/useMembership.js'

export function AppShell() {
  const navigate = useNavigate()
  const { user, logout } = useAuth()
  const { orgsQuery, orgs, activeOrgId, selectOrg } = useOrg()
  const membershipQuery = useMembership(activeOrgId)

  async function onLogout() {
    await logout()
    navigate('/login')
  }

  return (
    <>
      <div className="nav">
        <div className="nav-inner">
          <strong>MultiTenant PM</strong>
          <span className="pill">{user?.email}</span>

          {membershipQuery.data?.role ? <span className="pill">{membershipQuery.data.role}</span> : null}

          <NavLink to="/dashboard">Dashboard</NavLink>
          <NavLink to="/projects">Projects</NavLink>
          <NavLink to="/kanban">Kanban</NavLink>
          <NavLink to="/analytics">Analytics</NavLink>

          <div className="spacer" />

          <select
            className="input"
            style={{ width: 220 }}
            value={activeOrgId}
            onChange={(e) => selectOrg(e.target.value)}
            disabled={orgsQuery.isLoading || !orgs?.length}
          >
            <option value="">Select org</option>
            {(orgs || []).map((o) => (
              <option key={o.id} value={o.id}>
                {o.name}
              </option>
            ))}
          </select>

          <button className="btn" onClick={onLogout}>
            Logout
          </button>
        </div>
      </div>

      <Outlet />
    </>
  )
}

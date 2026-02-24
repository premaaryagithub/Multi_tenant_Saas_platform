import { useQuery } from '@tanstack/react-query'
import { useOrg } from '../context/OrgContext.jsx'
import { useMembership } from '../hooks/useMembership.js'
import { fetchAnalytics } from '../services/tasks.js'

export function DashboardPage() {
  const { activeOrg, activeOrgId, orgsQuery } = useOrg()
  const membershipQuery = useMembership(activeOrgId)

  const analyticsQuery = useQuery({
    queryKey: ['analytics', activeOrgId],
    queryFn: fetchAnalytics,
    enabled: !!activeOrgId,
  })

  if (orgsQuery.isLoading) {
    return (
      <div className="container">
        <div className="card">Loading organizations...</div>
      </div>
    )
  }

  if (!activeOrgId) {
    return (
      <div className="container">
        <div className="card">
          <div className="col">
            <h2 style={{ margin: 0 }}>Dashboard</h2>
            <div className="muted">Select an organization from the top-right dropdown.</div>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="container">
      <div className="col">
        <div className="card">
          <div className="row">
            <div className="col" style={{ gap: 6 }}>
              <h2 style={{ margin: 0 }}>{activeOrg?.name || 'Organization'}</h2>
              <div className="muted">Tenant-scoped workspace</div>
            </div>
            <div className="spacer" />
            {membershipQuery.isLoading ? <span className="muted">Loading role...</span> : null}
            {membershipQuery.data?.role ? <span className="pill">Role: {membershipQuery.data.role}</span> : null}
          </div>
        </div>

        <div className="grid-3">
          <div className="card">
            <div className="muted">Completion</div>
            <div style={{ fontSize: 28, fontWeight: 800 }}>
              {analyticsQuery.data ? `${analyticsQuery.data.completion_percentage}%` : '—'}
            </div>
          </div>
          <div className="card">
            <div className="muted">Overdue tasks</div>
            <div style={{ fontSize: 28, fontWeight: 800 }}>
              {analyticsQuery.data ? analyticsQuery.data.overdue_tasks : '—'}
            </div>
          </div>
          <div className="card">
            <div className="muted">Tasks per project</div>
            <div style={{ fontSize: 28, fontWeight: 800 }}>
              {analyticsQuery.data ? analyticsQuery.data.tasks_per_project?.length : '—'}
            </div>
          </div>
        </div>

        {analyticsQuery.isError ? (
          <div className="card error">Failed to load analytics.</div>
        ) : null}

        {analyticsQuery.isLoading ? (
          <div className="card">Loading stats...</div>
        ) : analyticsQuery.data ? (
          <div className="card">
            <div className="col">
              <strong>Top projects by task count</strong>
              <div className="muted">(cached on backend)</div>
              <div className="col" style={{ gap: 8 }}>
                {(analyticsQuery.data.tasks_per_project || []).slice(0, 5).map((p) => (
                  <div key={p.project_id} className="row">
                    <div style={{ fontWeight: 700 }}>{p['project__name']}</div>
                    <div className="spacer" />
                    <span className="pill">{p.count}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  )
}

import { useQuery } from '@tanstack/react-query'
import { useOrg } from '../context/OrgContext.jsx'
import { fetchAnalytics } from '../services/tasks.js'

export function AnalyticsPage() {
  const { activeOrgId } = useOrg()

  const analyticsQuery = useQuery({
    queryKey: ['analytics', activeOrgId],
    queryFn: fetchAnalytics,
    enabled: !!activeOrgId,
  })

  if (!activeOrgId) {
    return (
      <div className="container">
        <div className="card">Select an organization first.</div>
      </div>
    )
  }

  if (analyticsQuery.isLoading) {
    return (
      <div className="container">
        <div className="card">Loading analytics...</div>
      </div>
    )
  }

  if (analyticsQuery.isError) {
    return (
      <div className="container">
        <div className="card error">Failed to load analytics.</div>
      </div>
    )
  }

  const a = analyticsQuery.data

  return (
    <div className="container">
      <div className="col">
        <div className="row">
          <h2 style={{ margin: 0 }}>Analytics</h2>
          <div className="spacer" />
          <span className="pill">Cached</span>
        </div>

        <div className="grid-3">
          <div className="card">
            <div className="muted">Completion</div>
            <div style={{ fontSize: 28, fontWeight: 800 }}>{a.completion_percentage}%</div>
          </div>
          <div className="card">
            <div className="muted">Overdue tasks</div>
            <div style={{ fontSize: 28, fontWeight: 800 }}>{a.overdue_tasks}</div>
          </div>
          <div className="card">
            <div className="muted">Active projects</div>
            <div style={{ fontSize: 28, fontWeight: 800 }}>{a.tasks_per_project?.length || 0}</div>
          </div>
        </div>

        <div className="grid-2">
          <div className="card">
            <div className="col">
              <strong>Tasks per project</strong>
              <div className="col" style={{ gap: 10 }}>
                {(a.tasks_per_project || []).map((p) => (
                  <div key={p.project_id} className="row">
                    <div style={{ fontWeight: 700 }}>{p['project__name']}</div>
                    <div className="spacer" />
                    <span className="pill">{p.count}</span>
                  </div>
                ))}
                {(a.tasks_per_project || []).length === 0 ? <div className="muted">No data</div> : null}
              </div>
            </div>
          </div>

          <div className="card">
            <div className="col">
              <strong>Tasks completed per user</strong>
              <div className="col" style={{ gap: 10 }}>
                {(a.tasks_completed_per_user || []).map((u) => (
                  <div key={u.assignee_id} className="row">
                    <div style={{ fontWeight: 700 }}>{u['assignee__email']}</div>
                    <div className="spacer" />
                    <span className="pill">{u.count}</span>
                  </div>
                ))}
                {(a.tasks_completed_per_user || []).length === 0 ? <div className="muted">No data</div> : null}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

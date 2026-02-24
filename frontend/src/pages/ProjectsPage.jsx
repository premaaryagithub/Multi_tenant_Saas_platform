import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { listProjects, createProject } from '../services/projects.js'
import { useOrg } from '../context/OrgContext.jsx'
import { useMembership } from '../hooks/useMembership.js'

function canCreateProject(role) {
  return role === 'owner' || role === 'admin' || role === 'manager'
}

export function ProjectsPage() {
  const qc = useQueryClient()
  const { activeOrgId } = useOrg()
  const membershipQuery = useMembership(activeOrgId)
  const role = membershipQuery.data?.role

  const projectsQuery = useQuery({
    queryKey: ['projects', activeOrgId],
    queryFn: listProjects,
    enabled: !!activeOrgId,
  })

  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [error, setError] = useState('')

  const createMutation = useMutation({
    mutationFn: createProject,
    onSuccess: async () => {
      setName('')
      setDescription('')
      await qc.invalidateQueries({ queryKey: ['projects', activeOrgId] })
    },
  })

  const canCreate = useMemo(() => canCreateProject(role), [role])

  if (!activeOrgId) {
    return (
      <div className="container">
        <div className="card">Select an organization first.</div>
      </div>
    )
  }

  return (
    <div className="container">
      <div className="col">
        <div className="row">
          <h2 style={{ margin: 0 }}>Projects</h2>
          <div className="spacer" />
          <span className="muted">Tenant-scoped</span>
        </div>

        {projectsQuery.isLoading ? <div className="card">Loading projects...</div> : null}
        {projectsQuery.isError ? <div className="card error">Failed to load projects.</div> : null}

        {canCreate ? (
          <div className="card">
            <div className="col">
              <strong>Create project</strong>
              {error ? <div className="error">{error}</div> : null}
              <div className="grid-2">
                <input className="input" placeholder="Project name" value={name} onChange={(e) => setName(e.target.value)} />
                <input
                  className="input"
                  placeholder="Description (optional)"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                />
              </div>
              <button
                className="btn btn-primary"
                disabled={createMutation.isPending || !name}
                onClick={async () => {
                  setError('')
                  try {
                    await createMutation.mutateAsync({ name, description })
                  } catch (err) {
                    setError(err?.response?.data?.detail || 'Failed to create project')
                  }
                }}
              >
                {createMutation.isPending ? 'Creating...' : 'Create'}
              </button>
            </div>
          </div>
        ) : (
          <div className="card muted">Your role does not allow creating projects.</div>
        )}

        <div className="card">
          <div className="col">
            <strong>Project list</strong>
            <div className="muted">Click “Kanban” in the top nav to work with tasks.</div>
            <div className="col" style={{ gap: 10 }}>
              {(projectsQuery.data?.results || projectsQuery.data || []).map((p) => (
                <div key={p.id} className="row" style={{ padding: 10, border: '1px solid #e2e8f0', borderRadius: 12 }}>
                  <div className="col" style={{ gap: 2 }}>
                    <div style={{ fontWeight: 800 }}>{p.name}</div>
                    <div className="muted">{p.status || 'planning'}</div>
                  </div>
                  <div className="spacer" />
                  {typeof p.task_count !== 'undefined' ? <span className="pill">Tasks: {p.task_count}</span> : null}
                </div>
              ))}
              {projectsQuery.data && (projectsQuery.data?.results || projectsQuery.data).length === 0 ? (
                <div className="muted">No projects yet.</div>
              ) : null}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

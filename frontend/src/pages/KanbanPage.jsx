import { DndContext, PointerSensor, closestCenter, useSensor, useSensors } from '@dnd-kit/core'
import { SortableContext, verticalListSortingStrategy } from '@dnd-kit/sortable'
import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { listProjects } from '../services/projects.js'
import { listTasks, moveTask } from '../services/tasks.js'
import { useOrg } from '../context/OrgContext.jsx'
import { useMembership } from '../hooks/useMembership.js'
import { TaskModal } from '../components/TaskModal.jsx'

function canManageTasks(role) {
  return role === 'owner' || role === 'admin' || role === 'manager'
}

const COLUMNS = [
  { key: 'todo', title: 'Todo' },
  { key: 'in_progress', title: 'In Progress' },
  { key: 'done', title: 'Done' },
]

export function KanbanPage() {
  const qc = useQueryClient()
  const { activeOrgId } = useOrg()
  const membershipQuery = useMembership(activeOrgId)
  const role = membershipQuery.data?.role

  const projectsQuery = useQuery({
    queryKey: ['projects', activeOrgId],
    queryFn: listProjects,
    enabled: !!activeOrgId,
  })

  const [projectId, setProjectId] = useState('')
  const tasksQuery = useQuery({
    queryKey: ['tasks', activeOrgId, projectId],
    queryFn: async () => {
      const res = await listTasks(projectId ? { project: projectId, page_size: 200 } : { page_size: 200 })
      return res?.results || res
    },
    enabled: !!activeOrgId,
  })

  const [activeTask, setActiveTask] = useState(null)

  const moveMutation = useMutation({
    mutationFn: ({ taskId, status, position }) => moveTask(taskId, { status, position }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['tasks', activeOrgId, projectId] })
      await qc.invalidateQueries({ queryKey: ['analytics', activeOrgId] })
    },
  })

  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 5 } }))

  const tasksByStatus = useMemo(() => {
    const by = { todo: [], in_progress: [], done: [] }
    for (const t of tasksQuery.data || []) {
      if (by[t.status]) by[t.status].push(t)
    }
    return by
  }, [tasksQuery.data])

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
          <h2 style={{ margin: 0 }}>Kanban</h2>
          <div className="spacer" />
          <select
            className="input"
            style={{ width: 280 }}
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
            disabled={projectsQuery.isLoading}
          >
            <option value="">All projects</option>
            {(projectsQuery.data?.results || projectsQuery.data || []).map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>

        {tasksQuery.isLoading ? <div className="card">Loading tasks...</div> : null}
        {tasksQuery.isError ? <div className="card error">Failed to load tasks.</div> : null}

        <DndContext
          sensors={sensors}
          collisionDetection={closestCenter}
          onDragEnd={(e) => {
            const taskId = e.active?.id
            const overStatus = e.over?.id
            if (!taskId || !overStatus) return
            if (!canManageTasks(role) && role !== 'member') return
            moveMutation.mutate({ taskId, status: overStatus, position: 0 })
          }}
        >
          <div className="kanban">
            {COLUMNS.map((col) => (
              <KanbanColumn
                key={col.key}
                column={col}
                tasks={tasksByStatus[col.key]}
                onOpen={(t) => setActiveTask(t)}
              />
            ))}
          </div>
        </DndContext>

        {activeTask ? <TaskModal task={activeTask} onClose={() => setActiveTask(null)} /> : null}
      </div>
    </div>
  )
}

function KanbanColumn({ column, tasks, onOpen }) {
  return (
    <div className="kanban-col" id={column.key}>
      <div className="row" style={{ marginBottom: 10 }}>
        <strong>{column.title}</strong>
        <div className="spacer" />
        <span className="pill">{tasks.length}</span>
      </div>

      <SortableContext items={tasks.map((t) => t.id)} strategy={verticalListSortingStrategy}>
        <div className="col" style={{ gap: 10 }}>
          {tasks.map((t) => (
            <TaskCard key={t.id} task={t} onClick={() => onOpen(t)} />
          ))}
          {tasks.length === 0 ? <div className="muted">No tasks</div> : null}
        </div>
      </SortableContext>
    </div>
  )
}

function TaskCard({ task, onClick }) {
  return (
    <div className="task-card" id={task.id} onClick={onClick} style={{ cursor: 'pointer' }}>
      <div style={{ fontWeight: 800 }}>{task.title}</div>
      <div className="row" style={{ marginTop: 8 }}>
        <span className="pill">{task.priority}</span>
        {task.is_overdue ? <span className="pill" style={{ background: '#fee2e2' }}>Overdue</span> : null}
      </div>
    </div>
  )
}

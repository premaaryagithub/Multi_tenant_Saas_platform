import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { addComment, listComments, updateTask } from '../services/tasks.js'
import { Modal } from './Modal.jsx'

export function TaskModal({ task, onClose }) {
  const qc = useQueryClient()
  const [comment, setComment] = useState('')

  const commentsQuery = useQuery({
    queryKey: ['comments', task.id],
    queryFn: () => listComments(task.id),
  })

  const updateMutation = useMutation({
    mutationFn: (payload) => updateTask(task.id, payload),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['tasks'] })
    },
  })

  const commentMutation = useMutation({
    mutationFn: () => addComment(task.id, comment),
    onSuccess: async () => {
      setComment('')
      await qc.invalidateQueries({ queryKey: ['comments', task.id] })
      await qc.invalidateQueries({ queryKey: ['tasks'] })
    },
  })

  return (
    <Modal title={task.title} onClose={onClose}>
      <div className="grid-2">
        <div className="col">
          <div className="card">
            <div className="col">
              <strong>Details</strong>
              <div className="muted">{task.description || 'No description'}</div>

              <div className="row">
                <span className="pill">{task.priority}</span>
                <span className="pill">{task.status}</span>
                {task.is_overdue ? <span className="pill" style={{ background: '#fee2e2' }}>Overdue</span> : null}
              </div>

              <div className="grid-2">
                <div className="col" style={{ gap: 6 }}>
                  <label>Status</label>
                  <select
                    className="input"
                    value={task.status}
                    onChange={(e) => updateMutation.mutate({ status: e.target.value })}
                    disabled={updateMutation.isPending}
                  >
                    <option value="todo">Todo</option>
                    <option value="in_progress">In Progress</option>
                    <option value="in_review">In Review</option>
                    <option value="done">Done</option>
                  </select>
                </div>
                <div className="col" style={{ gap: 6 }}>
                  <label>Priority</label>
                  <select
                    className="input"
                    value={task.priority}
                    onChange={(e) => updateMutation.mutate({ priority: e.target.value })}
                    disabled={updateMutation.isPending}
                  >
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="urgent">Urgent</option>
                  </select>
                </div>
              </div>

              {updateMutation.isError ? <div className="error">Update failed.</div> : null}
            </div>
          </div>
        </div>

        <div className="col">
          <div className="card">
            <div className="col">
              <strong>Comments</strong>

              {commentsQuery.isLoading ? <div className="muted">Loading comments...</div> : null}
              {commentsQuery.isError ? <div className="error">Failed to load comments.</div> : null}

              <div className="col" style={{ gap: 10 }}>
                {(commentsQuery.data || []).map((c) => (
                  <div key={c.id} style={{ border: '1px solid #e2e8f0', borderRadius: 12, padding: 10 }}>
                    <div className="muted" style={{ fontSize: 12 }}>
                      {c.author?.email || 'Unknown'}
                    </div>
                    <div>{c.body}</div>
                  </div>
                ))}
                {(commentsQuery.data || []).length === 0 ? <div className="muted">No comments yet.</div> : null}
              </div>

              <div className="row" style={{ marginTop: 12 }}>
                <input
                  className="input"
                  placeholder="Write a comment"
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                />
                <button
                  className="btn btn-primary"
                  disabled={!comment || commentMutation.isPending}
                  onClick={() => commentMutation.mutate()}
                >
                  {commentMutation.isPending ? 'Posting...' : 'Post'}
                </button>
              </div>

              {commentMutation.isError ? <div className="error">Failed to post comment.</div> : null}
            </div>
          </div>
        </div>
      </div>
    </Modal>
  )
}

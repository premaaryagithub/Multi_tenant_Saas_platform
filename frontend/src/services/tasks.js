import { api } from './api.js'

export async function listTasks(params = {}) {
  const { data } = await api.get('/tasks/', { params })
  return data
}

export async function moveTask(taskId, payload) {
  const { data } = await api.patch(`/tasks/${taskId}/move/`, payload)
  return data
}

export async function updateTask(taskId, payload) {
  const { data } = await api.patch(`/tasks/${taskId}/`, payload)
  return data
}

export async function createTask(payload) {
  const { data } = await api.post('/tasks/', payload)
  return data
}

export async function listComments(taskId) {
  const { data } = await api.get(`/tasks/${taskId}/comments/`)
  return data
}

export async function addComment(taskId, body) {
  const { data } = await api.post(`/tasks/${taskId}/comments/`, { body })
  return data
}

export async function fetchAnalytics() {
  const { data } = await api.get('/tasks/analytics/')
  return data
}

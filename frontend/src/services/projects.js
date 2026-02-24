import { api } from './api.js'

export async function listProjects() {
  const { data } = await api.get('/projects/')
  return data
}

export async function createProject(payload) {
  const { data } = await api.post('/projects/', payload)
  return data
}

import { api } from './api.js'

export async function login(payload) {
  const { data } = await api.post('/auth/login/', payload)
  return data
}

export async function register(payload) {
  const { data } = await api.post('/auth/register/', payload)
  return data
}

export async function logout(refresh) {
  const { data } = await api.post('/auth/logout/', { refresh })
  return data
}

export async function fetchProfile() {
  const { data } = await api.get('/auth/profile/')
  return data
}

import { api } from './api.js'

export async function listOrganizations() {
  const { data } = await api.get('/organizations/')
  return data
}

export async function acceptInvitation(token) {
  const { data } = await api.post(`/organizations/invitations/${token}/accept/`)
  return data
}

export async function fetchCurrentMembership() {
  const { data } = await api.get('/organizations/current/membership/')
  return data
}

import { createContext, useContext, useEffect, useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { listOrganizations } from '../services/organizations.js'
import { useAuth } from './AuthContext.jsx'

const OrgContext = createContext(null)

export function OrgProvider({ children }) {
  const { isAuthenticated } = useAuth()
  const [activeOrgId, setActiveOrgId] = useState(localStorage.getItem('active_org_id') || '')

  const orgsQuery = useQuery({
    queryKey: ['orgs'],
    queryFn: listOrganizations,
    enabled: isAuthenticated,
  })

  useEffect(() => {
    if (isAuthenticated) orgsQuery.refetch()
  }, [isAuthenticated])

  useEffect(() => {
    if (!orgsQuery.data || orgsQuery.isLoading) return

    const orgs = orgsQuery.data?.results || orgsQuery.data || []

    if (!activeOrgId) {
      const first = orgs?.[0]
      if (first?.id) {
        localStorage.setItem('active_org_id', first.id)
        setActiveOrgId(first.id)
      }
      return
    }

    const exists = orgs?.some((o) => o.id === activeOrgId)
    if (!exists) {
      localStorage.removeItem('active_org_id')
      setActiveOrgId('')
    }
  }, [orgsQuery.data, orgsQuery.isLoading, activeOrgId])

  function selectOrg(id) {
    localStorage.setItem('active_org_id', id)
    setActiveOrgId(id)
  }

  const orgs = orgsQuery.data?.results || orgsQuery.data || []
  const activeOrg = orgs.find((o) => o.id === activeOrgId) || null

  const value = useMemo(
    () => ({
      orgsQuery,
      orgs,
      activeOrgId,
      activeOrg,
      selectOrg,
    }),
    [orgsQuery, orgs, activeOrgId, activeOrg]
  )

  return <OrgContext.Provider value={value}>{children}</OrgContext.Provider>
}

export function useOrg() {
  const ctx = useContext(OrgContext)
  if (!ctx) throw new Error('useOrg must be used within OrgProvider')
  return ctx
}

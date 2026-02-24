import { useQuery } from '@tanstack/react-query'
import { fetchCurrentMembership } from '../services/organizations.js'

export function useMembership(activeOrgId) {
  return useQuery({
    queryKey: ['membership', activeOrgId],
    queryFn: fetchCurrentMembership,
    enabled: !!localStorage.getItem('access') && !!activeOrgId,
  })
}

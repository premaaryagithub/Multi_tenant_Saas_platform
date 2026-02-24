import { createContext, useContext, useEffect, useMemo, useState } from 'react'
import { fetchProfile, login as apiLogin, logout as apiLogout, register as apiRegister } from '../services/auth.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  const isAuthenticated = !!localStorage.getItem('access')

  useEffect(() => {
    let ignore = false

    async function init() {
      try {
        if (!localStorage.getItem('access')) {
          if (!ignore) setUser(null)
          return
        }
        const profile = await fetchProfile()
        if (!ignore) setUser(profile)
      } catch {
        localStorage.removeItem('access')
        localStorage.removeItem('refresh')
        if (!ignore) setUser(null)
      } finally {
        if (!ignore) setLoading(false)
      }
    }

    init()
    return () => {
      ignore = true
    }
  }, [])

  async function login(payload) {
    const data = await apiLogin(payload)
    localStorage.setItem('access', data.access)
    localStorage.setItem('refresh', data.refresh)
    setUser(data.user)
    return data
  }

  async function register(payload) {
    const data = await apiRegister(payload)
    localStorage.setItem('access', data.access)
    localStorage.setItem('refresh', data.refresh)
    setUser(data.user)
    return data
  }

  async function logout() {
    const refresh = localStorage.getItem('refresh')
    try {
      if (refresh) await apiLogout(refresh)
    } finally {
      localStorage.removeItem('access')
      localStorage.removeItem('refresh')
      localStorage.removeItem('active_org_id')
      setUser(null)
    }
  }

  const value = useMemo(
    () => ({ user, setUser, loading, isAuthenticated, login, register, logout }),
    [user, loading, isAuthenticated]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { tokenStore } from '../api/client'
import { Auth } from '../api/endpoints'
import type { User } from '../api/types'

interface AuthState {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<User>
  register: (name: string, email: string, password: string) => Promise<User>
  logout: () => Promise<void>
  setUser: (u: User) => void
}

const Ctx = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(Boolean(tokenStore.get()))

  useEffect(() => {
    if (!tokenStore.get()) return
    Auth.me().then(setUser).catch(() => tokenStore.clear()).finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    const onLogout = () => setUser(null)
    window.addEventListener('edupredict:logout', onLogout)
    return () => window.removeEventListener('edupredict:logout', onLogout)
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    const t = await Auth.login(email, password)
    tokenStore.set(t.access_token)
    setUser(t.user)
    return t.user
  }, [])

  const register = useCallback(async (name: string, email: string, password: string) => {
    const t = await Auth.register(name, email, password)
    tokenStore.set(t.access_token)
    setUser(t.user)
    return t.user
  }, [])

  const logout = useCallback(async () => {
    try { await Auth.logout() } catch { /* токен мог истечь — всё равно выходим */ }
    tokenStore.clear()
    setUser(null)
  }, [])

  const value = useMemo(() => ({ user, loading, login, register, logout, setUser }), [user, loading, login, register, logout])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useAuth(): AuthState {
  const v = useContext(Ctx)
  if (!v) throw new Error('useAuth вне AuthProvider')
  return v
}

export const HOME: Record<string, string> = { admin: '/admin', teacher: '/dashboard', student: '/me' }

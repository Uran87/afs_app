import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { api, ApiError } from './api'
import type { User } from './types'

interface AuthContextValue {
  user: User | null
  loading: boolean
  authRequired: boolean
  login: (username: string, password: string) => Promise<void>
  logout: () => Promise<void>
  refresh: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)
  const [authRequired, setAuthRequired] = useState(false)

  const refresh = useCallback(async () => {
    try {
      const current = await api.me()
      setUser(current)
    } catch (error) {
      if (error instanceof ApiError && [401, 403].includes(error.status)) {
        setUser(null)
      } else {
        throw error
      }
    }
  }, [])

  useEffect(() => {
    let mounted = true
    ;(async () => {
      try {
        await api.csrf()
        await refresh()
      } catch {
        // сеть/бэкенд недоступны — покажем экран входа
      } finally {
        if (mounted) setLoading(false)
      }
    })()
    return () => {
      mounted = false
    }
  }, [refresh])

  useEffect(() => {
    const handler = () => {
      if (user) setAuthRequired(true)
    }
    window.addEventListener('auth:required', handler)
    return () => window.removeEventListener('auth:required', handler)
  }, [user])

  const login = useCallback(async (username: string, password: string) => {
    await api.csrf()
    const logged = await api.login(username, password)
    setUser(logged)
    setAuthRequired(false)
  }, [])

  const logout = useCallback(async () => {
    await api.logout().catch(() => undefined)
    setUser(null)
    setAuthRequired(false)
  }, [])

  const value = useMemo(
    () => ({ user, loading, authRequired, login, logout, refresh }),
    [user, loading, authRequired, login, logout, refresh],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth должен использоваться внутри AuthProvider')
  return context
}

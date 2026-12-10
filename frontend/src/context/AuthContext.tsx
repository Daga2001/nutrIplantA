import { createContext, useContext, useEffect, useState, ReactNode } from 'react'
import { authApi, refreshSession } from '../services/api'
import { clearSession, getUser, setSession, subscribe, type AuthenticatedBody, type SessionUser } from '../features/auth/session'

export const LOGOUT_OK = 'La sesión ha finalizado correctamente.'
export const LOGOUT_FAILED = 'No fue posible cerrar la sesión. Intente nuevamente.'

interface AuthContextType {
  user: SessionUser | null
  isLoading: boolean
  isAuthenticated: boolean
  completeLogin: (body: AuthenticatedBody) => void
  /** HU_NTP_04: revoca la sesión en el servidor y borra el token en memoria. */
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthContextType | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<SessionUser | null>(getUser())
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    const unsubscribe = subscribe(setUser)
    // Al abrir o recargar la página, la cookie HttpOnly permite recuperar la sesión.
    refreshSession().finally(() => setIsLoading(false))
    return unsubscribe
  }, [])

  const logout = async () => {
    // Si el servidor no confirma, la sesión sigue abierta y se muestra el error (numeral 4).
    await authApi.logout()
    clearSession()
  }

  return (
    <AuthContext.Provider value={{ user, isLoading, isAuthenticated: !!user, completeLogin: setSession, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth debe usarse dentro de AuthProvider')
  return ctx
}

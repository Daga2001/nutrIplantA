/**
 * Sesión web (HU_NTP_02, criterio T3).
 *
 * El access token vive solo en memoria: no se guarda en localStorage ni en
 * sessionStorage. El refresh token viaja en la cookie HttpOnly que pone el
 * servidor; el navegador la manda sola a /api/v1/auth/refresh y /logout.
 */
export type Role = 'AGRICULTOR' | 'SUPERVISOR' | 'INVESTIGADOR' | 'ADMIN'

export interface SessionUser {
  id: string
  username: string | null
  full_name: string
  role: Role
  email: string | null
}

export interface AuthenticatedBody {
  status: 'authenticated'
  message: string
  access_token: string
  user: SessionUser
}

type Listener = (user: SessionUser | null) => void

let accessToken: string | null = null
let currentUser: SessionUser | null = null
const listeners = new Set<Listener>()

export function setSession(body: AuthenticatedBody) {
  accessToken = body.access_token
  currentUser = body.user
  listeners.forEach((listener) => listener(currentUser))
}

export function clearSession() {
  accessToken = null
  currentUser = null
  listeners.forEach((listener) => listener(null))
}

export const getAccessToken = () => accessToken
export const getUser = () => currentUser

export function subscribe(listener: Listener) {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

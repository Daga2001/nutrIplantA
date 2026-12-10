import axios from 'axios'
import { clearSession, getAccessToken, setSession, type AuthenticatedBody } from '../features/auth/session'

const API_URL = '/api'

export const api = axios.create({
  baseURL: API_URL,
  headers: { 'Content-Type': 'application/json' },
})

// El access token está en memoria (session.ts); nunca en localStorage (HU_NTP_02 T3).
api.interceptors.request.use((config) => {
  const token = getAccessToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

let refreshing: Promise<boolean> | null = null

/** Pide un access token nuevo con la cookie HttpOnly. Una sola petición a la vez. */
export function refreshSession(): Promise<boolean> {
  if (!refreshing) {
    refreshing = axios
      .post<AuthenticatedBody>(`${API_URL}/v1/auth/refresh`, undefined, { withCredentials: true })
      .then((response) => {
        setSession(response.data)
        return true
      })
      .catch(() => {
        clearSession()
        return false
      })
      .finally(() => {
        refreshing = null
      })
  }
  return refreshing
}

// Si el access token venció, se renueva una vez y se repite la petición.
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config as (typeof error.config & { _retried?: boolean }) | undefined
    const url: string = original?.url ?? ''
    const isAuthCall = url.startsWith('/v1/auth/')
    if (error.response?.status === 401 && original && !original._retried && !isAuthCall) {
      original._retried = true
      if (await refreshSession()) return api(original)
      window.location.assign('/login')
    }
    return Promise.reject(error)
  }
)

// ============================================================
// Auth
// ============================================================
export type SecondStepMethod = 'email' | 'sms' | 'totp'

export interface SecondStepBody {
  status: 'second_step_required'
  challenge_id: string
  methods: { method: SecondStepMethod; destination: string | null }[]
  default_method: SecondStepMethod
  expires_at: string
}

export const authApi = {
  usernameAvailability: (username: string, signal?: AbortSignal) =>
    api.get<{ username: string; available: boolean }>('/v1/auth/usernames/availability', { params: { username }, signal, timeout: 10000 }),

  login: (identifier: string, password: string, remember: boolean) =>
    api.post<AuthenticatedBody | SecondStepBody>('/v1/auth/login', { identifier, password, remember, client: 'web' }, { withCredentials: true }),

  sendCode: (challenge_id: string, method: SecondStepMethod) =>
    api.post<{ message: string; destination: string | null; resend_after: number }>('/v1/auth/login/second-step/code', { challenge_id, method }),

  verifyCode: (challenge_id: string, method: SecondStepMethod, code: string) =>
    api.post<AuthenticatedBody>('/v1/auth/login/second-step/verify', { challenge_id, method, code }, { withCredentials: true }),

  register: (payload: { username: string; email: string | null; full_name: string; password: string; confirm_password: string; role: 'INVESTIGADOR'; policy_accepted: true }) =>
    api.post('/v1/auth/register', payload),

  logout: () =>
    api.post<{ message: string }>('/v1/auth/logout', undefined, { withCredentials: true }),

  me: () =>
    api.get('/v1/auth/me'),

  // HU_NTP_03: recuperar la contraseña. El token va en el cuerpo, nunca en la URL.
  recoverRequest: (identificador: string) =>
    api.post<{ message: string }>('/v1/auth/recuperar', { identificador }),

  recoverCheck: (token: string) =>
    api.post<RecoveryAccount>('/v1/auth/recuperar/enlace', { token }),

  recoverReset: (token: string, password: string, confirmacion: string) =>
    api.post<RecoveryAccount>('/v1/auth/recuperar/restablecer', { token, password, confirmacion }),
}

export interface RecoveryAccount {
  cuenta: string
  plataforma: 'web' | 'app'
  message: string | null
}

// ============================================================
// Cultivos
// ============================================================
export const cultivosApi = {
  listar: () =>
    api.get('/v1/diagnostico/cultivos'),

  crear: (data: {
    nombre_finca: string
    variedad: string
    vereda?: string
    fila?: string
    subparcela?: string
    notas?: string
  }) => api.post('/v1/diagnostico/cultivos', data),

  obtener: (id: string) =>
    api.get(`/v1/diagnostico/cultivos/${id}`),

  actualizar: (id: string, data: Partial<{
    nombre_finca: string
    variedad: string
    vereda: string
    fila: string
    subparcela: string
    notas: string
  }>) => api.put(`/v1/diagnostico/cultivos/${id}`, data),

  eliminar: (id: string) =>
    api.delete(`/v1/diagnostico/cultivos/${id}`),

  diagnosticos: (id: string) =>
    api.get(`/v1/diagnostico/cultivos/${id}/diagnosticos`),
}

// ============================================================
// Diagnósticos
// ============================================================
export const diagnosticosApi = {
  crear: (cultivo_id: string, foto_url: string) =>
    api.post('/v1/diagnostico/diagnosticos', { cultivo_id, foto_url }),

  listar: (limit = 20, offset = 0) =>
    api.get('/v1/diagnostico/diagnosticos', { params: { limit, offset } }),

  obtener: (id: string) =>
    api.get(`/v1/diagnostico/diagnosticos/${id}`),
}

// ============================================================
// Planes de abono
// ============================================================
export const planesApi = {
  generar: (diagnostico_id: string) =>
    api.post('/v1/diagnostico/planes', { diagnostico_id }),

  listar: () =>
    api.get('/v1/diagnostico/planes'),
}

// ============================================================
// Recordatorios
// ============================================================
export const recordatoriosApi = {
  listar: () =>
    api.get('/v1/diagnostico/recordatorios'),

  completar: (id: string, notas = '') =>
    api.patch(`/v1/diagnostico/recordatorios/${id}/completar`, { notas }),
}

// ============================================================
// Admin
// ============================================================
export const adminApi = {
  listarUsuarios: () =>
    api.get('/v1/admin/users'),

  listarPendientes: () =>
    api.get('/v1/admin/users/pendientes'),

  aprobar: (user_id: string, rol: string) =>
    api.post(`/v1/admin/users/${user_id}/aprobar`, { rol }),

  rechazar: (user_id: string) =>
    api.post(`/v1/admin/users/${user_id}/rechazar`),

  desactivar: (user_id: string) =>
    api.post(`/v1/admin/users/${user_id}/desactivar`),
}

export default api

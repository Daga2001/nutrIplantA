/** HU_NTP_05, parte de seguridad de Mi perfil. */
import { api } from '../../services/api'

export interface Seguridad {
  dos_pasos: boolean
  siempre_activa: boolean
  correo: boolean
  celular: string | null
  app_codigos: boolean
  message: string | null
}

export interface AppCodigos {
  clave: string
  uri: string
  qr: string
}

export const securityApi = {
  estado: () => api.get<Seguridad>('/v1/auth/me/seguridad').then((r) => r.data),
  dosPasos: (activo: boolean) => api.put<Seguridad>('/v1/auth/me/seguridad/dos-pasos', { activo }).then((r) => r.data),
  enviarCodigo: (celular: string) =>
    api.post<{ message: string; reenviar_en: number }>('/v1/auth/me/celular/codigo', { celular }).then((r) => r.data),
  verificarCelular: (celular: string, codigo: string) =>
    api.post<Seguridad>('/v1/auth/me/celular/verificar', { celular, codigo }).then((r) => r.data),
  iniciarApp: () => api.post<AppCodigos>('/v1/auth/me/app-codigos').then((r) => r.data),
  activarApp: (codigo: string) =>
    api.post<Seguridad>('/v1/auth/me/app-codigos/activar', { codigo }).then((r) => r.data),
}

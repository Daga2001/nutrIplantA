import { api } from '../../services/api'

export type SortKey = 'nombre' | 'usuario' | 'correo' | 'registrada'

export interface PendingAccount {
  id: string
  full_name: string
  username: string | null
  email: string | null
  registered_at: string
}

export interface PendingPage {
  items: PendingAccount[]
  page: number
  page_size: number
  total: number
  pages: number
  message: string | null
}

export const accountsApi = {
  pending: (page: number, sort: SortKey, direction: 'asc' | 'desc') =>
    api.get<PendingPage>('/v1/admin/accounts/pending', { params: { page, sort, direction } }),
  approve: (id: string) => api.post<{ message: string }>(`/v1/admin/accounts/${id}/approve`),
  reject: (id: string, reason: string) => api.post<{ message: string }>(`/v1/admin/accounts/${id}/reject`, { reason }),
}

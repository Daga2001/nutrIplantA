// @vitest-environment jsdom
/** HU_NTP_42: W-16 Cuentas por aprobar y W-16b Rechazar cuenta. */
import { afterEach, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import AccountsPage, { formatRegistered } from '../AccountsPage'
import { accountsApi } from '../accountsApi'

vi.mock('../accountsApi', () => ({ accountsApi: { pending: vi.fn(), approve: vi.fn(), reject: vi.fn() } }))
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

const ana = { id: 'a', full_name: 'Juan Camilo Vélez', username: 'jc.velez', email: null, registered_at: new Date(2026, 9, 22, 8, 14).toISOString() }
const maria = { id: 'm', full_name: 'María Fernanda Ruiz', username: 'mf.ruiz', email: 'mf.ruiz@universidad.edu.co', registered_at: new Date(2026, 9, 24, 16, 40).toISOString() }
const page = (items: object[], extra: object = {}) => ({ data: { items, page: 1, page_size: 10, total: items.length, pages: 1, message: items.length ? null : 'No existen cuentas pendientes de aprobación.', ...extra } })
const httpError = (status: number, message: string) => Object.assign(new Error('x'), { isAxiosError: true, response: { status, data: { message } } })

async function show(items: object[], extra: object = {}) {
  vi.mocked(accountsApi.pending).mockResolvedValue(page(items, extra) as never)
  await act(async () => { render(<AccountsPage />) })
}

it('sin cuentas pendientes muestra el mensaje del backlog', async () => {
  await show([])
  expect(screen.getByText('No existen cuentas pendientes de aprobación.')).toBeTruthy()
  expect(screen.queryByRole('table')).toBeNull()
  expect(accountsApi.pending).toHaveBeenCalledWith(1, 'registrada', 'asc')
})

it('muestra nombre, usuario, correo («—» si no tiene) y fecha, de la más antigua a la más reciente', async () => {
  await show([ana, maria])
  const rows = screen.getAllByRole('row')
  expect(within(rows[1]).getByText('Juan Camilo Vélez')).toBeTruthy()
  expect(within(rows[1]).getByText('—')).toBeTruthy()
  expect(within(rows[1]).getByText('22 oct. 2026, 8:14 a. m.')).toBeTruthy()
  expect(within(rows[2]).getByText('24 oct. 2026, 4:40 p. m.')).toBeTruthy()
  expect(screen.getByText('Página 1 de 1 · 10 por página')).toBeTruthy()
  expect(screen.getByRole('columnheader', { name: /Registrada/ }).getAttribute('aria-sort')).toBe('ascending')
  expect(formatRegistered(new Date(2026, 0, 5, 0, 3).toISOString())).toBe('5 ene. 2026, 12:03 a. m.')
})

it('ordena al tocar un encabezado y cambia de página', async () => {
  await show([ana, maria], { total: 12, pages: 2 })
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: /^Nombre/ })) })
  expect(accountsApi.pending).toHaveBeenLastCalledWith(1, 'nombre', 'asc')
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: /^Nombre/ })) })
  expect(accountsApi.pending).toHaveBeenLastCalledWith(1, 'nombre', 'desc')
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: /Siguiente/ })) })
  expect(accountsApi.pending).toHaveBeenLastCalledWith(2, 'nombre', 'desc')
})

it('aprobar muestra el mensaje y vuelve a cargar la lista', async () => {
  await show([ana, maria])
  vi.mocked(accountsApi.approve).mockResolvedValueOnce({ data: { message: 'Cuenta aprobada correctamente.' } } as never)
  vi.mocked(accountsApi.pending).mockResolvedValueOnce(page([maria]) as never)
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Aprobar la cuenta de Juan Camilo Vélez' })) })
  expect(accountsApi.approve).toHaveBeenCalledWith('a')
  expect(screen.getByRole('status').textContent).toContain('Cuenta aprobada correctamente.')
  expect(screen.queryByText('Juan Camilo Vélez')).toBeNull()
})

it('si otro administrador ya la atendió, lo dice', async () => {
  await show([ana])
  vi.mocked(accountsApi.approve).mockRejectedValueOnce(httpError(409, 'La cuenta ya fue atendida.'))
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Aprobar la cuenta de Juan Camilo Vélez' })) })
  expect(screen.getByRole('alert').textContent).toContain('La cuenta ya fue atendida.')
})

it('error técnico al aprobar', async () => {
  await show([ana])
  vi.mocked(accountsApi.approve).mockRejectedValueOnce(new Error('down'))
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Aprobar la cuenta de Juan Camilo Vélez' })) })
  expect(screen.getByRole('alert').textContent).toContain('No fue posible procesar la cuenta. Intente nuevamente.')
})

it('rechazar pide el motivo, permite cancelar y confirma', async () => {
  await show([ana, maria])
  fireEvent.click(screen.getByRole('button', { name: 'Rechazar la cuenta de María Fernanda Ruiz' }))
  const dialog = screen.getByRole('dialog', { name: 'Rechazar la cuenta de María Fernanda Ruiz' })
  expect(within(dialog).getByText(/se le avisa por correo/)).toBeTruthy()
  expect((within(dialog).getByLabelText('Motivo del rechazo') as HTMLTextAreaElement).maxLength).toBe(300)
  fireEvent.click(within(dialog).getByRole('button', { name: 'Cancelar' }))
  expect(screen.queryByRole('dialog')).toBeNull()

  fireEvent.click(screen.getByRole('button', { name: 'Rechazar la cuenta de Juan Camilo Vélez' }))
  const second = screen.getByRole('dialog')
  expect(within(second).queryByText(/se le avisa por correo/)).toBeNull()
  await act(async () => { fireEvent.click(within(second).getByRole('button', { name: 'Confirmar' })) })
  expect(within(second).getByRole('alert').textContent).toContain('Debe indicar el motivo del rechazo.')
  expect(accountsApi.reject).not.toHaveBeenCalled()

  vi.mocked(accountsApi.reject).mockResolvedValueOnce({ data: { message: 'Cuenta rechazada correctamente.' } } as never)
  fireEvent.change(within(second).getByLabelText('Motivo del rechazo'), { target: { value: '  No pertenece a un grupo vinculado.  ' } })
  await act(async () => { fireEvent.click(within(second).getByRole('button', { name: 'Confirmar' })) })
  expect(accountsApi.reject).toHaveBeenCalledWith('a', 'No pertenece a un grupo vinculado.')
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(screen.getByRole('status').textContent).toContain('Cuenta rechazada correctamente.')
})

it('Escape cierra el cuadro de rechazo', async () => {
  await show([ana])
  fireEvent.click(screen.getByRole('button', { name: 'Rechazar la cuenta de Juan Camilo Vélez' }))
  fireEvent.keyDown(window, { key: 'Escape' })
  expect(screen.queryByRole('dialog')).toBeNull()
})

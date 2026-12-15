// @vitest-environment jsdom
/** HU_NTP_05, parte de seguridad: W-15, W-15a y W-15c. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import ProfilePage, { PROFILE_MSG } from '../ProfilePage'
import AppCodigosPage from '../AppCodigosPage'
import { securityApi } from '../securityApi'

const auth = vi.hoisted(() => ({ user: { id: 'u', full_name: 'Ana Rojas Mejía', username: 'ana.rojas', email: null, role: 'INVESTIGADOR' } }))
vi.mock('../../../context/AuthContext', () => ({ useAuth: () => auth }))
vi.mock('../securityApi', () => ({
  securityApi: { estado: vi.fn(), dosPasos: vi.fn(), enviarCodigo: vi.fn(), verificarCelular: vi.fn(), iniciarApp: vi.fn(), activarApp: vi.fn() },
}))

const base = { dos_pasos: false, siempre_activa: false, correo: false, celular: null, app_codigos: false, message: null }

beforeEach(() => {
  auth.user.role = 'INVESTIGADOR'
  vi.mocked(securityApi.estado).mockResolvedValue(base)
})
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

async function abrir(path = '/perfil') {
  await act(async () => {
    render(
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/perfil" element={<ProfilePage />} />
          <Route path="/perfil/app-codigos" element={<AppCodigosPage />} />
        </Routes>
      </MemoryRouter>,
    )
  })
}

it('comprueba el celular con el código del SMS y lo muestra como forma de recibir el código', async () => {
  await abrir()
  expect(screen.getByText('Sin celular comprobado')).toBeTruthy()
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Enviar código por SMS' })) })
  expect(screen.getByText(PROFILE_MSG.phoneMissing)).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Celular (opcional)'), { target: { value: '300 123 4567' } })
  vi.mocked(securityApi.enviarCodigo).mockResolvedValue({ message: 'Listo. Le enviamos el código por mensaje de texto al celular terminado en 4567.', reenviar_en: 30 })
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Enviar código por SMS' })) })
  expect(securityApi.enviarCodigo).toHaveBeenCalledWith('300 123 4567')
  expect(screen.getByRole('button', { name: /Enviar código por SMS \(30 s\)/ })).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Código que le llegó por SMS'), { target: { value: '12a3456' } })
  vi.mocked(securityApi.verificarCelular).mockResolvedValue({ ...base, celular: '4567', message: PROFILE_MSG.ok })
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Guardar cambios' })) })
  expect(securityApi.verificarCelular).toHaveBeenCalledWith('300 123 4567', '123456')
  expect(screen.getByRole('status').textContent).toContain(PROFILE_MSG.ok)
  expect(screen.getByText('Celular terminado en 4567')).toBeTruthy()
})

it('el interruptor enciende la verificación en dos pasos y muestra el error del servidor', async () => {
  await abrir()
  const sw = screen.getByRole('switch', { name: 'Pedir un código cada vez que inicie sesión' })
  expect(sw.getAttribute('aria-checked')).toBe('false')
  vi.mocked(securityApi.dosPasos).mockRejectedValueOnce(Object.assign(new Error('x'), {
    isAxiosError: true,
    response: { status: 422, data: { message: 'Para activarla, primero configure una forma de recibir el código: correo, celular o app de códigos.' } },
  }))
  await act(async () => { fireEvent.click(sw) })
  expect(screen.getByRole('alert').textContent).toContain('primero configure una forma')
  vi.mocked(securityApi.dosPasos).mockResolvedValueOnce({ ...base, dos_pasos: true, correo: true, message: PROFILE_MSG.ok })
  await act(async () => { fireEvent.click(sw) })
  expect(securityApi.dosPasos).toHaveBeenLastCalledWith(true)
  expect(screen.getByRole('switch').getAttribute('aria-checked')).toBe('true')
})

it('para el administrador dice «Siempre activa» y no tiene interruptor', async () => {
  auth.user.role = 'ADMIN'
  vi.mocked(securityApi.estado).mockResolvedValue({ ...base, dos_pasos: true, siempre_activa: true, correo: true })
  await abrir()
  expect(screen.getByText('Siempre activa')).toBeTruthy()
  expect(screen.queryByRole('switch')).toBeNull()
  expect(screen.getByText(/Para los administradores no se puede deshabilitar desde aquí/)).toBeTruthy()
})

it('W-15c muestra el QR y la clave y activa la app con el código', async () => {
  vi.mocked(securityApi.iniciarApp).mockResolvedValue({ clave: 'JBSW Y3DP EHPK 3PXP', uri: 'otpauth://x', qr: 'data:image/png;base64,AAAA' })
  await abrir('/perfil/app-codigos')
  expect(screen.getByTestId('clave').textContent).toBe('JBSW Y3DP EHPK 3PXP')
  expect(screen.getByAltText(/Código QR/).getAttribute('src')).toBe('data:image/png;base64,AAAA')
  fireEvent.change(screen.getByLabelText('Código de la app'), { target: { value: '305118' } })
  vi.mocked(securityApi.activarApp).mockResolvedValue({ ...base, app_codigos: true, message: PROFILE_MSG.ok })
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Activar la app de códigos' })) })
  expect(securityApi.activarApp).toHaveBeenCalledWith('305118')
  expect(screen.getByRole('status').textContent).toContain(PROFILE_MSG.ok)
})

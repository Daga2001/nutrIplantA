// @vitest-environment jsdom
/** HU_NTP_02 (web) y HU_NTP_04: mensajes del backlog, pista de plataforma, bloqueo, segundo paso y cierre. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import LoginPage, { formatRetryTime } from '../LoginPage'
import Shell from '../../shell/Shell'
import HomePage, { greeting } from '../../shell/HomePage'
import { AuthProvider } from '../../../context/AuthContext'
import { authApi, refreshSession } from '../../../services/api'
import { clearSession, getAccessToken, setSession } from '../session'

vi.mock('../../../services/api', () => ({
  authApi: { login: vi.fn(), sendCode: vi.fn(), verifyCode: vi.fn(), logout: vi.fn() },
  refreshSession: vi.fn(),
}))

const ana = { id: '1', username: 'ana.rojas', full_name: 'Ana Rojas Mejía', role: 'INVESTIGADOR' as const, email: null }
const authenticated = { status: 'authenticated' as const, message: 'Inicio de sesión realizado correctamente.', access_token: 'token-1', user: ana }

function axiosError(status: number, data: object) {
  return Object.assign(new Error('http'), { isAxiosError: true, response: { status, data } })
}

function renderApp(start = '/login') {
  return render(
    <MemoryRouter initialEntries={[start]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/inicio" element={<Shell><HomePage /></Shell>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  )
}

async function fillAndSubmit(identifier: string, password: string, remember = false) {
  fireEvent.change(screen.getByLabelText('Usuario o correo'), { target: { value: identifier } })
  fireEvent.change(screen.getByLabelText('Contraseña'), { target: { value: password } })
  if (remember) fireEvent.click(screen.getByRole('checkbox', { name: 'Recordarme' }))
  await act(async () => {
    fireEvent.click(screen.getByRole('button', { name: 'Iniciar sesión' }))
  })
}

beforeEach(() => {
  vi.mocked(refreshSession).mockResolvedValue(false)
})
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
  clearSession()
})

it('muestra los elementos de W-01', async () => {
  renderApp()
  expect(screen.getByRole('heading', { name: 'Iniciar sesión' })).toBeTruthy()
  expect((screen.getByLabelText('Contraseña') as HTMLInputElement).type).toBe('password')
  expect((screen.getByLabelText('Contraseña') as HTMLInputElement).maxLength).toBe(64)
  expect(screen.getByRole('checkbox', { name: 'Recordarme' })).toBeTruthy()
  expect(screen.getAllByRole('link', { name: '¿Olvidó su contraseña?' })).toHaveLength(1)
  expect(screen.getByRole('link', { name: 'Registrarme' }).getAttribute('href')).toBe('/register')
  expect(screen.getByText('Agricultores y supervisores: use la app del celular.')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Mostrar contraseña' }))
  expect((screen.getByLabelText('Contraseña') as HTMLInputElement).type).toBe('text')
})

it('pide los dos campos sin llamar al servidor', async () => {
  renderApp()
  await fillAndSubmit('', '')
  expect(screen.getByRole('alert').textContent).toContain('Debe ingresar el correo electrónico y la contraseña.')
  await fillAndSubmit('carlos@correo', 'Clave-123')
  expect(screen.getByText('El correo electrónico no tiene un formato válido.')).toBeTruthy()
  expect(authApi.login).not.toHaveBeenCalled()
})

it('entra, guarda el token solo en memoria y saluda', async () => {
  vi.mocked(authApi.login).mockResolvedValueOnce({ data: authenticated } as never)
  renderApp()
  await fillAndSubmit(' ana.rojas ', 'Investiga2026!', true)
  expect(authApi.login).toHaveBeenCalledWith('ana.rojas', 'Investiga2026!', true)
  expect(await screen.findByText('Inicio de sesión realizado correctamente.')).toBeTruthy()
  expect(screen.getByRole('heading', { name: /, Ana$/ })).toBeTruthy()
  expect(getAccessToken()).toBe('token-1')
  expect(window.localStorage.length).toBe(0)
  expect(window.sessionStorage.length).toBe(0)
})

it('usuario o contraseña incorrectos con la pista de la plataforma', async () => {
  vi.mocked(authApi.login).mockRejectedValueOnce(axiosError(401, {
    error: 'invalid_credentials', message: 'Usuario o contraseña incorrectos.',
    hint: 'Si usted es agricultor o supervisor, entre desde la app del celular.',
  }))
  renderApp()
  await fillAndSubmit('carlos', 'Clave-123')
  const alert = screen.getByRole('alert')
  expect(alert.textContent).toContain('Usuario o contraseña incorrectos.')
  expect(alert.textContent).toContain('Si usted es agricultor o supervisor, entre desde la app del celular.')
})

it('cuenta pendiente sin correo muestra W-01b con la recomendación', async () => {
  vi.mocked(authApi.login).mockRejectedValueOnce(axiosError(403, {
    error: 'account_pending',
    message: 'Su cuenta está pendiente de aprobación. Cuando un administrador la apruebe, podrá entrar con estos mismos datos.',
    note: 'Usted no registró un correo, así que no le avisaremos cuando aprueben su cuenta.',
  }))
  renderApp()
  await fillAndSubmit('ana', 'Investiga2026!')
  expect(screen.getByText(/pendiente de aprobación\. Cuando un administrador/)).toBeTruthy()
  expect(screen.getByRole('note').textContent).toContain('no registró un correo')
})

it('bloqueo de 15 minutos con la hora y el botón para crear una contraseña nueva', async () => {
  const retryAt = new Date(2026, 11, 10, 9, 47)
  vi.mocked(authApi.login).mockRejectedValueOnce(axiosError(429, {
    error: 'login_locked', message: 'Demasiados intentos fallidos. Intente de nuevo en 15 minutos.',
    retry_at: retryAt.toISOString(),
  }))
  renderApp()
  await fillAndSubmit('carlos', 'Clave-123')
  expect(screen.getByText('Demasiados intentos fallidos. Intente de nuevo en 15 minutos.')).toBeTruthy()
  expect(screen.getByText(`Podrá intentar a las ${formatRetryTime(retryAt)}`)).toBeTruthy()
  expect(screen.getByRole('link', { name: 'Crear una contraseña nueva' }).getAttribute('href')).toBe('/recuperar')
  expect(formatRetryTime(retryAt)).toMatch(/^9:47\s?a/)
})

it('error no anticipado', async () => {
  vi.mocked(authApi.login).mockRejectedValueOnce(new Error('network'))
  renderApp()
  await fillAndSubmit('carlos', 'Clave-123')
  expect(screen.getByRole('alert').textContent).toContain('No fue posible iniciar sesión. Intente nuevamente.')
})

it('segundo paso por correo: enviar, reenviar con espera, código incorrecto y entrar', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  vi.mocked(authApi.login).mockResolvedValueOnce({ data: {
    status: 'second_step_required', challenge_id: 'c-1', default_method: 'email', expires_at: '',
    methods: [{ method: 'email', destination: 'die•••@univalle.edu.co' }, { method: 'sms', destination: '4567' }, { method: 'totp', destination: null }],
  } } as never)
  vi.mocked(authApi.sendCode).mockResolvedValue({ data: { message: 'Listo. Le enviamos el código a su correo die•••@univalle.edu.co.', destination: 'die•••@univalle.edu.co', resend_after: 30 } } as never)
  vi.mocked(authApi.verifyCode)
    .mockRejectedValueOnce(axiosError(400, { error: 'code_invalid', message: 'El código de verificación no es válido.' }))
    .mockResolvedValueOnce({ data: { ...authenticated, user: { ...ana, role: 'ADMIN', full_name: 'Diego Pardo' } } } as never)
  renderApp()
  await fillAndSubmit('diego', 'Admin-2026!')
  expect(screen.getByRole('heading', { name: 'Confirme que es usted' })).toBeTruthy()
  expect(screen.getByText('die•••@univalle.edu.co')).toBeTruthy()
  expect(screen.getByText('Celular terminado en 4567')).toBeTruthy()
  expect(screen.getByText('Google Authenticator u otra app gratuita')).toBeTruthy()
  expect((screen.getByRole('radio', { name: /Correo electrónico/ }) as HTMLInputElement).checked).toBe(true)

  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Enviar código' })) })
  expect(authApi.sendCode).toHaveBeenCalledWith('c-1', 'email')
  expect(screen.getByRole('status').textContent).toContain('Le enviamos el código')
  const resend = screen.getByRole('button', { name: /Reenviar código \(30 s\)/ }) as HTMLButtonElement
  expect(resend.disabled).toBe(true)
  await act(async () => { vi.advanceTimersByTime(30_000) })
  expect((screen.getByRole('button', { name: 'Reenviar código' }) as HTMLButtonElement).disabled).toBe(false)

  const verify = screen.getByRole('button', { name: 'Verificar y entrar' }) as HTMLButtonElement
  fireEvent.change(screen.getByLabelText('Código de verificación'), { target: { value: '12a34' } })
  expect((screen.getByLabelText('Código de verificación') as HTMLInputElement).value).toBe('1234')
  expect(verify.disabled).toBe(true)
  fireEvent.change(screen.getByLabelText('Código de verificación'), { target: { value: '000000' } })
  await act(async () => { fireEvent.click(verify) })
  expect(screen.getByRole('alert').textContent).toContain('El código de verificación no es válido.')
  fireEvent.change(screen.getByLabelText('Código de verificación'), { target: { value: '482913' } })
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Verificar y entrar' })) })
  expect(authApi.verifyCode).toHaveBeenLastCalledWith('c-1', 'email', '482913')
  expect(await screen.findByRole('heading', { name: /, Diego$/ })).toBeTruthy()
  vi.useRealTimers()
})

it('con la app de códigos no se envía nada; si el intento venció vuelve al formulario', async () => {
  vi.mocked(authApi.login).mockResolvedValueOnce({ data: {
    status: 'second_step_required', challenge_id: 'c-2', default_method: 'totp', expires_at: '',
    methods: [{ method: 'totp', destination: null }],
  } } as never)
  vi.mocked(authApi.verifyCode).mockRejectedValueOnce(axiosError(401, {
    error: 'challenge_expired', message: 'No fue posible iniciar sesión. Intente nuevamente.',
  }))
  renderApp()
  await fillAndSubmit('carlos', 'Clave-123')
  expect(screen.queryByRole('button', { name: 'Enviar código' })).toBeNull()
  fireEvent.change(screen.getByLabelText('Código de verificación'), { target: { value: '123456' } })
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Verificar y entrar' })) })
  expect(screen.getByRole('heading', { name: 'Iniciar sesión' })).toBeTruthy()
  expect(screen.getByRole('alert').textContent).toContain('No fue posible iniciar sesión. Intente nuevamente.')
})

it('HU_NTP_04: cerrar sesión desde el menú lateral borra el token y vuelve con el mensaje', async () => {
  setSession(authenticated)
  vi.mocked(refreshSession).mockResolvedValue(true)
  vi.mocked(authApi.logout).mockResolvedValueOnce({ data: { message: 'La sesión ha finalizado correctamente.' } } as never)
  renderApp('/inicio')
  expect(screen.getByRole('navigation', { name: 'Menú principal' })).toBeTruthy()
  expect(screen.getByText('Investigador')).toBeTruthy()
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Cerrar sesión' })) })
  await waitFor(() => expect(screen.getByText('La sesión ha finalizado correctamente.')).toBeTruthy())
  expect(getAccessToken()).toBeNull()
})

it('HU_NTP_04: si el servidor falla, muestra el error y la sesión sigue', async () => {
  setSession(authenticated)
  vi.mocked(refreshSession).mockResolvedValue(true)
  vi.mocked(authApi.logout).mockRejectedValueOnce(new Error('down'))
  renderApp('/inicio')
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Cerrar sesión' })) })
  expect(screen.getByRole('alert').textContent).toContain('No fue posible cerrar la sesión. Intente nuevamente.')
  expect(getAccessToken()).toBe('token-1')
})

it('saludo según la hora', () => {
  expect(greeting(new Date(2026, 0, 1, 8))).toBe('Buenos días')
  expect(greeting(new Date(2026, 0, 1, 15))).toBe('Buenas tardes')
  expect(greeting(new Date(2026, 0, 1, 20))).toBe('Buenas noches')
})

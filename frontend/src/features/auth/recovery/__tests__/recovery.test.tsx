// @vitest-environment jsdom
/** HU_NTP_03: W-03, W-03b, W-04, su versión del celular (M-03c) y el enlace vencido (M-03d). */
import { afterEach, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import RecoverPage from '../RecoverPage'
import ResetPasswordPage from '../ResetPasswordPage'
import { RECOVERY } from '../texts'
import { authApi } from '../../../../services/api'

vi.mock('../../../../services/api', () => ({
  authApi: { recoverRequest: vi.fn(), recoverCheck: vi.fn(), recoverReset: vi.fn() },
}))

function Login() {
  const state = useLocation().state as { farewell?: string } | null
  return <p>Pantalla de inicio: {state?.farewell}</p>
}

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
  window.history.replaceState(null, '', '/')
})

async function abrir(path: string) {
  await act(async () => {
    render(
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/recuperar" element={<RecoverPage />} />
          <Route path="/restablecer-contrasena" element={<ResetPasswordPage />} />
          <Route path="/login" element={<Login />} />
        </Routes>
      </MemoryRouter>,
    )
  })
}

const http = (status: number, data: object) => Object.assign(new Error('http'), { response: { status, data } })

it('W-03 valida el campo y W-03b muestra el mismo mensaje y deja pedir otro enlace', async () => {
  await abrir('/recuperar')
  expect(screen.getByText('Si no registró un correo')).toBeTruthy()
  expect(screen.queryByText(/código de 6 números/)).toBeNull()
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Enviar enlace al correo' })) })
  expect(screen.getByText(RECOVERY.identifierMissing)).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Usuario o correo'), { target: { value: 'ana@correo' } })
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Enviar enlace al correo' })) })
  expect(screen.getByText(RECOVERY.emailFormat)).toBeTruthy()
  expect(authApi.recoverRequest).not.toHaveBeenCalled()

  vi.mocked(authApi.recoverRequest).mockResolvedValue({ data: { message: RECOVERY.sent } } as never)
  fireEvent.change(screen.getByLabelText('Usuario o correo'), { target: { value: ' ana.rojas ' } })
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Enviar enlace al correo' })) })
  expect(authApi.recoverRequest).toHaveBeenCalledWith('ana.rojas')
  expect(screen.getByRole('heading', { name: 'Revise su correo' })).toBeTruthy()
  expect(screen.getByText(RECOVERY.sent)).toBeTruthy()
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Enviar otro enlace' })) })
  expect(authApi.recoverRequest).toHaveBeenCalledTimes(2)
})

it('W-03 muestra el error técnico del servidor', async () => {
  vi.mocked(authApi.recoverRequest).mockRejectedValue(http(429, { message: RECOVERY.failed }))
  await abrir('/recuperar')
  fireEvent.change(screen.getByLabelText('Usuario o correo'), { target: { value: 'ana.rojas' } })
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Enviar enlace al correo' })) })
  expect(screen.getByText(RECOVERY.failed)).toBeTruthy()
})

it('W-04 valida el enlace, las reglas y vuelve a Iniciar sesión con el mensaje', async () => {
  window.history.replaceState(null, '', '/restablecer-contrasena#token=abc123')
  vi.mocked(authApi.recoverCheck).mockResolvedValue({ data: { cuenta: 'ana@universidad.edu.co', plataforma: 'web', message: null } } as never)
  await abrir('/restablecer-contrasena')
  expect(authApi.recoverCheck).toHaveBeenCalledWith('abc123')
  expect(window.location.hash).toBe('')
  expect(screen.getByText('Para la cuenta ana@universidad.edu.co')).toBeTruthy()
  expect(screen.queryByText(/navegador del celular/)).toBeNull()

  fireEvent.change(screen.getByLabelText('Nueva contraseña'), { target: { value: 'corta' } })
  fireEvent.change(screen.getByLabelText('Confirmar contraseña'), { target: { value: 'otra' } })
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Guardar contraseña' })) })
  expect(screen.getByText(RECOVERY.passwordRules)).toBeTruthy()
  expect(screen.getByText(RECOVERY.mismatch)).toBeTruthy()
  expect(authApi.recoverReset).not.toHaveBeenCalled()

  vi.mocked(authApi.recoverReset).mockResolvedValue({ data: { cuenta: 'ana@universidad.edu.co', plataforma: 'web', message: RECOVERY.done } } as never)
  fireEvent.change(screen.getByLabelText('Nueva contraseña'), { target: { value: 'Uva-Isabella7' } })
  fireEvent.change(screen.getByLabelText('Confirmar contraseña'), { target: { value: 'Uva-Isabella7' } })
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Guardar contraseña' })) })
  expect(authApi.recoverReset).toHaveBeenCalledWith('abc123', 'Uva-Isabella7', 'Uva-Isabella7')
  expect(screen.getByText(`Pantalla de inicio: ${RECOVERY.done}`)).toBeTruthy()
})

it('M-03c en el celular: textos de la app y el aviso de volver a la app', async () => {
  window.history.replaceState(null, '', '/restablecer-contrasena#token=movil')
  vi.mocked(authApi.recoverCheck).mockResolvedValue({ data: { cuenta: 'carlos@correo.com', plataforma: 'app', message: null } } as never)
  vi.mocked(authApi.recoverReset).mockResolvedValue({ data: { cuenta: 'carlos@correo.com', plataforma: 'app', message: RECOVERY.done } } as never)
  await abrir('/restablecer-contrasena')
  expect(screen.getByText('Esta página se abrió en el navegador del celular desde el enlace del correo.')).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Nueva contraseña'), { target: { value: 'Uva-Isabella7' } })
  fireEvent.change(screen.getByLabelText('Confirmar contraseña'), { target: { value: 'Uva-Isabella7' } })
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Guardar contraseña' })) })
  expect(screen.getByText(RECOVERY.done)).toBeTruthy()
  expect(screen.getByText('Vuelva a la app e inicie sesión con la contraseña nueva.')).toBeTruthy()
})

it('M-03d: enlace vencido al abrir, al guardar o sin token', async () => {
  window.history.replaceState(null, '', '/restablecer-contrasena#token=viejo')
  vi.mocked(authApi.recoverCheck).mockRejectedValue(http(410, { message: RECOVERY.linkInvalid }))
  await abrir('/restablecer-contrasena')
  expect(screen.getByRole('heading', { name: 'Este enlace ya no sirve' })).toBeTruthy()
  expect(screen.getByText(RECOVERY.linkInvalid)).toBeTruthy()
  expect(screen.getByRole('link', { name: 'Pedir un enlace nuevo' }).getAttribute('href')).toBe('/recuperar')
  cleanup()

  window.history.replaceState(null, '', '/restablecer-contrasena#token=dos')
  vi.mocked(authApi.recoverCheck).mockResolvedValue({ data: { cuenta: 'ana.rojas', plataforma: 'web', message: null } } as never)
  vi.mocked(authApi.recoverReset).mockRejectedValue(http(410, { message: RECOVERY.linkInvalid }))
  await abrir('/restablecer-contrasena')
  fireEvent.change(screen.getByLabelText('Nueva contraseña'), { target: { value: 'Uva-Isabella7' } })
  fireEvent.change(screen.getByLabelText('Confirmar contraseña'), { target: { value: 'Uva-Isabella7' } })
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Guardar contraseña' })) })
  expect(screen.getByRole('heading', { name: 'Este enlace ya no sirve' })).toBeTruthy()
  cleanup()

  await abrir('/restablecer-contrasena')
  expect(screen.getByRole('heading', { name: 'Este enlace ya no sirve' })).toBeTruthy()
})

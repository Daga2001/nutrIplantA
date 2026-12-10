// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { AuthProvider } from '../../context/AuthContext'
import RegisterPage from './RegisterPage'
import { authApi } from '../../services/api'

vi.mock('../../services/api', () => ({ authApi: { register: vi.fn() }, refreshSession: vi.fn(() => Promise.resolve(false)) }))
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

it('registers only researchers without requiring email and shows pending/no-email outcome', async () => {
  vi.mocked(authApi.register).mockResolvedValue({
    data: {
      message:
        'Su cuenta fue registrada y está pendiente de aprobación. Le avisaremos por correo cuando un administrador la apruebe.',
    },
  } as never)
  render(
    <MemoryRouter>
      <AuthProvider>
        <RegisterPage />
      </AuthProvider>
    </MemoryRouter>,
  )
  fireEvent.change(screen.getByLabelText('Nombre completo'), {
    target: { value: 'Ana Rojas' },
  })
  fireEvent.change(screen.getByLabelText('Nombre de usuario'), {
    target: { value: 'ana.rojas' },
  })
  fireEvent.change(screen.getByLabelText('Contraseña'), {
    target: { value: 'Investiga2026!' },
  })
  fireEvent.change(screen.getByLabelText('Confirmar contraseña'), {
    target: { value: 'Investiga2026!' },
  })
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(screen.getByRole('button', { name: 'Registrarme' }))
  await waitFor(() =>
    expect(authApi.register).toHaveBeenCalledWith(
      expect.objectContaining({
        username: 'ana.rojas',
        email: null,
        role: 'INVESTIGADOR',
        policy_accepted: true,
      }),
    ),
  )
  expect(await screen.findByText('Su cuenta fue registrada')).toBeTruthy()
  expect(screen.getByText(/No le llegará ningún aviso/)).toBeTruthy()
})

it('requires policy consent with inline exact errors and makes no request', async () => {
  render(
    <MemoryRouter>
      <AuthProvider>
        <RegisterPage />
      </AuthProvider>
    </MemoryRouter>,
  )
  fireEvent.click(screen.getByRole('button', { name: 'Registrarme' }))
  expect(
    await screen.findByText(
      'Debe aceptar la política de tratamiento de datos personales para registrarse.',
    ),
  ).toBeTruthy()
  expect(authApi.register).not.toHaveBeenCalled()
})

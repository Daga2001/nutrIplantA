// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import RegisterPage from './RegisterPage'
import { authApi } from '../../services/api'

vi.mock('../../services/api', () => ({ authApi: { register: vi.fn() } }))
afterEach(() => { cleanup(); vi.clearAllMocks() })

it('W02b renders the supplied leaf wordmark and exact no-email outcome', async () => {
  vi.mocked(authApi.register).mockResolvedValue({ data: {} } as never)
  render(<MemoryRouter><RegisterPage /></MemoryRouter>)
  for (const [label, value] of Object.entries({
    'Nombre completo': 'Ana Rojas',
    'Nombre de usuario': 'ana.rojas',
    'Contraseña': 'Investiga2026!',
    'Confirmar contraseña': 'Investiga2026!',
  })) fireEvent.change(screen.getByLabelText(label), { target: { value } })
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(screen.getByRole('button', { name: 'Registrarme' }))
  await screen.findByRole('heading', { name: 'Su cuenta fue registrada' })
  const logo = screen.getByRole('img', { name: 'NutrI-PlantA' })
  expect(logo.querySelectorAll('svg path').length).toBe(2)
  expect(screen.getByText('Su cuenta fue registrada y está pendiente de aprobación. Si registró un correo, le avisaremos allí cuando un administrador la apruebe.')).toBeTruthy()
  expect(screen.getByText(/No le llegará ningún aviso/)).toBeTruthy()
})

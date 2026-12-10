// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import RegisterPage from './RegisterPage'
import { authApi } from '../../services/api'
vi.mock('../../services/api', () => ({ authApi: { register: vi.fn() } }))
afterEach(() => { cleanup(); vi.clearAllMocks() })
const valid = { 'Nombre completo': 'Ana Rojas', 'Nombre de usuario': 'ana.rojas', Contraseña: 'Investiga2026!', 'Confirmar contraseña': 'Investiga2026!', 'Correo electrónico (opcional, recomendado)': '' }
it.each([
  ['Nombre completo', 'ab', 'Escriba su nombre completo, entre 3 y 100 caracteres.'],
  ['Nombre de usuario', 'josé', 'El nombre de usuario solo puede tener letras sin tilde, números, punto y guion bajo, sin espacios.'],
  ['Contraseña', 'weak', 'La contraseña no cumple los requisitos mínimos de seguridad.'],
  ['Confirmar contraseña', 'Different1!', 'Las contraseñas no coinciden.'],
  ['Correo electrónico (opcional, recomendado)', 'bad@email', 'El correo electrónico ingresado no tiene un formato válido.'],
])('validates %s inline before contacting the API', async (field, value, error) => {
  render(<MemoryRouter><RegisterPage /></MemoryRouter>)
  for (const [label, text] of Object.entries(valid)) fireEvent.change(screen.getByLabelText(label), { target: { value: label === field ? value : text } })
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(screen.getByRole('button', { name: 'Registrarme' }))
  expect(await screen.findByText(error)).toBeTruthy()
  expect(authApi.register).not.toHaveBeenCalled()
})

// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import RegisterPage from './RegisterPage'
import { authApi } from '../../services/api'

vi.mock('../../services/api', () => ({ authApi: { register: vi.fn(), usernameAvailability: vi.fn() } }))
afterEach(() => { cleanup(); vi.clearAllMocks() })

it('keeps new-password autofill semantics when either password is shown', () => {
  render(<MemoryRouter><RegisterPage /></MemoryRouter>)
  for (const [label, button] of [['Contraseña', 'Mostrar contraseña'], ['Confirmar contraseña', 'Mostrar confirmación']]) {
    const input = screen.getByLabelText(label) as HTMLInputElement
    expect(input.type).toBe('password')
    expect(input.autocomplete).toBe('new-password')
    fireEvent.click(screen.getByRole('button', { name: button }))
    expect(input.type).toBe('text')
    expect(input.autocomplete).toBe('new-password')
  }
})

it.each(['', 'ana@example.org'])('uses the submitted email (%s) for the completed account, not in-flight edits', async (email) => {
  let complete!: () => void
  vi.mocked(authApi.register).mockImplementationOnce(() => new Promise(resolve => {
    complete = () => resolve({ data: {} } as never)
  }))
  render(<MemoryRouter><RegisterPage /></MemoryRouter>)
  for (const [label, value] of Object.entries({
    'Nombre completo': 'Ana Rojas', 'Nombre de usuario': 'ana.rojas',
    Contraseña: 'Investiga2026!', 'Confirmar contraseña': 'Investiga2026!',
    'Correo electrónico (opcional, recomendado)': email,
  })) fireEvent.change(screen.getByLabelText(label), { target: { value } })
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(screen.getByRole('button', { name: 'Registrarme' }))
  fireEvent.change(screen.getByLabelText('Correo electrónico (opcional, recomendado)'), {
    target: { value: email ? '' : 'edited@example.org' },
  })
  await act(async () => complete())
  expect(screen.getByRole('heading', { name: 'Su cuenta fue registrada' })).toBeTruthy()
  expect(!!screen.queryByText(/No le llegará ningún aviso/)).toBe(!email)
  expect(screen.queryByLabelText('Contraseña')).toBeNull()
})

it('associates every help control with its tooltip and preserves the supplied emphasis', () => {
  render(<MemoryRouter><RegisterPage /></MemoryRouter>)
  for (const name of ['Nombre completo', 'Nombre de usuario', 'Contraseña', 'Confirmar contraseña', 'Correo electrónico']) {
    const button = screen.getByRole('button', { name: `Ayuda sobre: ${name}` })
    const id = button.getAttribute('aria-describedby')
    expect(id).toBeTruthy()
    const tooltip = document.getElementById(id!)!
    expect(tooltip.getAttribute('role')).toBe('tooltip')
    if (['Nombre de usuario', 'Contraseña', 'Correo electrónico'].includes(name)) {
      expect([...tooltip.querySelectorAll('b')].map(node => node.textContent)).toEqual(['Para qué sirve:', 'Qué acepta:', 'Ejemplo:'])
    }
  }
})

it.each([new Error('local transport unavailable'), { isAxiosError: true, response: { status: 500, data: {} } }])('shows the exact generic failure and permits retry after a failed request', async (failure) => {
  vi.mocked(authApi.register).mockRejectedValueOnce(failure)
  render(<MemoryRouter><RegisterPage /></MemoryRouter>)
  for (const [label, value] of Object.entries({
    'Nombre completo': 'Ana Rojas', 'Nombre de usuario': 'ana.rojas',
    Contraseña: 'Investiga2026!', 'Confirmar contraseña': 'Investiga2026!',
  })) fireEvent.change(screen.getByLabelText(label), { target: { value } })
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(screen.getByRole('button', { name: 'Registrarme' }))
  expect(await screen.findByText('No fue posible completar el registro. Intente nuevamente.')).toBeTruthy()
  expect((screen.getByRole('button', { name: 'Registrarme' }) as HTMLButtonElement).disabled).toBe(false)
  expect(screen.queryByRole('heading', { name: 'Su cuenta fue registrada' })).toBeNull()
})

it.each([7, 8, 64, 65])('counts password Unicode characters at the server-defined %i boundary', async (length) => {
  vi.mocked(authApi.register).mockResolvedValue({ data: {} } as never)
  render(<MemoryRouter><RegisterPage /></MemoryRouter>)
  const password = `Aa1!${'🌱'.repeat(length - 4)}`
  for (const [label, value] of Object.entries({
    'Nombre completo': 'Ana Rojas', 'Nombre de usuario': 'ana.rojas',
    Contraseña: password, 'Confirmar contraseña': password,
  })) fireEvent.change(screen.getByLabelText(label), { target: { value } })
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(screen.getByRole('button', { name: 'Registrarme' }))
  if (length >= 8 && length <= 64) {
    await screen.findByRole('heading', { name: 'Su cuenta fue registrada' })
    expect(authApi.register).toHaveBeenCalledOnce()
  } else {
    expect(screen.getByText('La contraseña no cumple los requisitos mínimos de seguridad.')).toBeTruthy()
    expect(authApi.register).not.toHaveBeenCalled()
  }
})

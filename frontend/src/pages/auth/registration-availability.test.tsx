// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import RegisterPage from './RegisterPage'
import { authApi } from '../../services/api'

vi.mock('../../services/api', () => ({ authApi: { register: vi.fn(), usernameAvailability: vi.fn() } }))
afterEach(() => { cleanup(); vi.useRealTimers(); vi.clearAllMocks() })

it('final409 overrides green and editing the username clears the stale duplicate error', async () => {
  vi.useFakeTimers()
  vi.mocked(authApi.usernameAvailability).mockResolvedValue({ data: { username: 'available.user', available: true } } as never)
  const duplicate = 'Ese nombre de usuario ya lo tiene otra persona. Pruebe con otro, por ejemplo carlos.ramirez.'
  vi.mocked(authApi.register).mockRejectedValue({ isAxiosError: true, response: { status: 409, data: { error: 'username_already_registered', fields: { username: duplicate }, message: duplicate } } })
  render(<MemoryRouter><RegisterPage /></MemoryRouter>)
  for (const [label,value] of Object.entries({ 'Nombre completo': 'Ana Rojas', 'Nombre de usuario': 'available.user', 'Contraseña': 'Investiga2026!', 'Confirmar contraseña': 'Investiga2026!' })) {
    fireEvent.change(screen.getByLabelText(label), { target: { value } })
  }
  await act(async () => { vi.advanceTimersByTime(400) })
  expect(screen.getByText('Nadie más lo tiene').classList.contains('ok')).toBe(true)
  fireEvent.click(screen.getByRole('checkbox'))
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Registrarme' })) })
  expect(screen.getByText('Nadie más lo tiene').classList.contains('ok')).toBe(false)
  expect(screen.getAllByText(duplicate).length).toBeGreaterThan(0)
  fireEvent.change(screen.getByLabelText('Nombre de usuario'), { target: { value: 'different.user' } })
  expect(screen.queryAllByText(duplicate).length).toBe(0)
})

it('debounces400ms, ignores stale results and keeps unavailable responses neutral', async () => {
  vi.useFakeTimers()
  let first!: (value: unknown) => void
  let second!: (value: unknown) => void
  vi.mocked(authApi.usernameAvailability)
    .mockImplementationOnce(() => new Promise(resolve => { first = resolve }) as never)
    .mockImplementationOnce(() => new Promise(resolve => { second = resolve }) as never)
    .mockRejectedValueOnce(new Error('offline'))
  render(<MemoryRouter><RegisterPage /></MemoryRouter>)
  const input = screen.getByLabelText('Nombre de usuario')
  const green = () => screen.getByText('Nadie más lo tiene').classList.contains('ok')
  fireEvent.change(input, { target: { value: 'inválido' } })
  await act(async () => { vi.advanceTimersByTime(500) })
  expect(authApi.usernameAvailability).not.toHaveBeenCalled()
  fireEvent.change(input, { target: { value: 'first.user' } })
  await act(async () => { vi.advanceTimersByTime(399) })
  expect(authApi.usernameAvailability).not.toHaveBeenCalled()
  await act(async () => { vi.advanceTimersByTime(1) })
  expect(authApi.usernameAvailability).toHaveBeenCalledTimes(1)
  fireEvent.change(input, { target: { value: 'second.user' } })
  await act(async () => { vi.advanceTimersByTime(400) })
  await act(async () => { second({ data: { username: 'second.user', available: true } }) })
  expect(green()).toBe(true)
  await act(async () => { first({ data: { username: 'first.user', available: false } }) })
  expect(green()).toBe(true)
  fireEvent.change(input, { target: { value: 'third.user' } })
  expect(green()).toBe(false)
  await act(async () => { vi.advanceTimersByTime(400) })
  expect(green()).toBe(false)
})

it('associates an advisory taken error with the username input', async () => {
  vi.useFakeTimers()
  vi.mocked(authApi.usernameAvailability).mockResolvedValue({ data: { username: 'taken.user', available: false } } as never)
  render(<MemoryRouter><RegisterPage /></MemoryRouter>)
  const input = screen.getByLabelText('Nombre de usuario')
  fireEvent.change(input, { target: { value: 'taken.user' } })
  await act(async () => { vi.advanceTimersByTime(400) })
  expect(input.getAttribute('aria-invalid')).toBe('true')
  expect(input.classList.contains('bad')).toBe(true)
  expect(document.getElementById(input.getAttribute('aria-describedby')!)?.textContent).toContain('Ese nombre de usuario ya lo tiene otra persona.')
})

it('does not apply a late registration conflict to an edited username', async () => {
  let reject!: (error: unknown) => void
  vi.mocked(authApi.register).mockImplementationOnce(() => new Promise((_resolve, fail) => { reject = fail }))
  render(<MemoryRouter><RegisterPage /></MemoryRouter>)
  for (const [label, value] of Object.entries({ 'Nombre completo': 'Ana Rojas', 'Nombre de usuario': 'old.user', Contraseña: 'Investiga2026!', 'Confirmar contraseña': 'Investiga2026!' })) {
    fireEvent.change(screen.getByLabelText(label), { target: { value } })
  }
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(screen.getByRole('button', { name: 'Registrarme' }))
  fireEvent.change(screen.getByLabelText('Nombre de usuario'), { target: { value: 'new.user' } })
  const duplicate = 'Ese nombre de usuario ya lo tiene otra persona. Pruebe con otro, por ejemplo carlos.ramirez.'
  await act(async () => reject({ isAxiosError: true, response: { status: 409, data: { fields: { username: duplicate }, message: duplicate } } }))
  expect(screen.queryAllByText(duplicate)).toHaveLength(0)
  expect(screen.getByText('Nadie más lo tiene').classList.contains('ok')).toBe(false)
})

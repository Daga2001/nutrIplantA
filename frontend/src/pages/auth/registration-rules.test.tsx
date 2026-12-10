// @vitest-environment jsdom
import { expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import RegisterPage from './RegisterPage'

it('shows both username length boundaries and live password feedback', () => {
  render(<MemoryRouter><RegisterPage /></MemoryRouter>)
  expect(screen.getByText('De 4 a 20 caracteres')).toBeTruthy()
  expect(screen.getByText('Entre 8 y 64 caracteres')).toBeTruthy()
  expect(screen.queryByRole('combobox')).toBeNull()
})

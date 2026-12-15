/**
 * Armazón de la web con el menú lateral del prototipo (Componente · Menú lateral, SideW).
 * HU_NTP_04 A1: «Cerrar sesión» queda al final del menú, en todas las pantallas.
 * El menú solo muestra las secciones que ya existen en la plataforma.
 */
import { ReactNode, useState } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { LOGOUT_FAILED, LOGOUT_OK, useAuth } from '../../context/AuthContext'
import type { Role } from '../auth/session'
import { Icon } from '../auth/LoginPage'
import '../auth/registration.css'
import '../auth/session-screens.css'

export interface NavItem {
  to: string
  label: string
  icon: string
}

/** Secciones construidas por rol. Se agregan a medida que se terminan las historias. */
export const NAV_BY_ROLE: Partial<Record<Role, NavItem[]>> = {
  INVESTIGADOR: [
    { to: '/inicio', label: 'Inicio', icon: 'home' },
    { to: '/dataset', label: 'Dataset de entrenamiento', icon: 'photo_library' },
    { to: '/perfil', label: 'Mi perfil', icon: 'person' },
  ],
  ADMIN: [
    { to: '/inicio', label: 'Inicio', icon: 'home' },
    { to: '/admin/cuentas', label: 'Cuentas por aprobar', icon: 'how_to_reg' },
    { to: '/perfil', label: 'Mi perfil', icon: 'person' },
  ],
}

export const ROLE_TEXT: Record<Role, string> = {
  INVESTIGADOR: 'Investigador',
  ADMIN: 'Administrador',
  AGRICULTOR: 'Agricultor',
  SUPERVISOR: 'Supervisor',
}

export function Logo() {
  return (
    <span className="logo" role="img" aria-label="NutrI-PlantA">
      <span aria-hidden="true">
        N
        <span className="lu">
          u
          <svg className="lv" viewBox="0 0 100 90" aria-hidden="true">
            <path fill="#0B6138" d="M50 88C22 80 2 52 4 4C34 12 56 44 50 88Z" />
            <path fill="#2E9E5E" d="M50 88C78 80 98 52 96 4C66 12 44 44 50 88Z" />
          </svg>
        </span>
        trI-PlantA
      </span>
    </span>
  )
}

export default function Shell({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  if (!user) return null
  const items = NAV_BY_ROLE[user.role] ?? []

  async function signOut() {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      await logout()
      navigate('/login', { replace: true, state: { farewell: LOGOUT_OK } })
    } catch {
      setError(LOGOUT_FAILED)
      setBusy(false)
    }
  }

  return (
    <div className="registration">
      <div className="w">
        <div className="side">
          <nav className="sidenav" aria-label="Menú principal">
            <NavLink className="mark" to="/inicio">
              <Logo />
            </NavLink>
            {items.map((item) => (
              <NavLink key={item.to} to={item.to} className={({ isActive }) => (isActive ? 'sl on' : 'sl')}>
                {({ isActive }) => (
                  <>
                    <Icon filled={isActive}>{item.icon}</Icon>
                    <span>{item.label}</span>
                  </>
                )}
              </NavLink>
            ))}
            <div className="who">
              <p className="name">{user.full_name}</p>
              <p className="sm">{ROLE_TEXT[user.role]}</p>
              <button type="button" className="sl" onClick={signOut} disabled={busy}>
                <Icon>logout</Icon>
                <span>Cerrar sesión</span>
              </button>
            </div>
          </nav>
        </div>
        <main className="main">
          {error && (
            <div className="note red" role="alert">
              <Icon>error</Icon>
              <span>{error}</span>
            </div>
          )}
          {children}
        </main>
      </div>
    </div>
  )
}

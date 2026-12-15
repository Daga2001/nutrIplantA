import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext'
import LoginPage from './features/auth/LoginPage'
import RegisterPage from './pages/auth/RegisterPage'
import RecoverPage from './features/auth/recovery/RecoverPage'
import ResetPasswordPage from './features/auth/recovery/ResetPasswordPage'
import Shell from './features/shell/Shell'
import HomePage from './features/shell/HomePage'
import AccountsPage from './features/admin/AccountsPage'
import DatasetPage from './features/dataset/DatasetPage'
import CargarMuestraPage from './features/dataset/CargarMuestraPage'
import ProfilePage from './features/profile/ProfilePage'
import AppCodigosPage from './features/profile/AppCodigosPage'
import type { Role } from './features/auth/session'

// A4: la web es para investigadores y administradores.
const WEB_ROLES: Role[] = ['INVESTIGADOR', 'ADMIN']

function RequireAuth({ children, roles = WEB_ROLES }: { children: React.ReactNode; roles?: Role[] }) {
  const { user, isLoading } = useAuth()
  if (isLoading)
    return (
      <div className="registration">
        <main className="auth short">
          <p className="lead" role="status">
            Cargando…
          </p>
        </main>
      </div>
    )
  if (!user) return <Navigate to="/login" replace />
  if (!roles.includes(user.role)) return <Navigate to="/inicio" replace />
  return <Shell>{children}</Shell>
}

function PublicOnly({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth()
  if (!isLoading && user) return <Navigate to="/inicio" replace />
  return <>{children}</>
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<PublicOnly><LoginPage /></PublicOnly>} />
      <Route path="/register" element={<RegisterPage />} />
      {/* HU_NTP_03: públicas, con o sin sesión (el correo «Yo no fui» también llega aquí). */}
      <Route path="/recuperar" element={<RecoverPage />} />
      <Route path="/restablecer-contrasena" element={<ResetPasswordPage />} />
      <Route path="/inicio" element={<RequireAuth><HomePage /></RequireAuth>} />
      <Route path="/admin/cuentas" element={<RequireAuth roles={['ADMIN']}><AccountsPage /></RequireAuth>} />
      <Route path="/dataset" element={<RequireAuth roles={['INVESTIGADOR']}><DatasetPage /></RequireAuth>} />
      <Route path="/dataset/cargar" element={<RequireAuth roles={['INVESTIGADOR']}><CargarMuestraPage /></RequireAuth>} />
      <Route path="/perfil" element={<RequireAuth><ProfilePage /></RequireAuth>} />
      <Route path="/perfil/app-codigos" element={<RequireAuth><AppCodigosPage /></RequireAuth>} />
      <Route path="*" element={<Navigate to="/inicio" replace />} />
    </Routes>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  )
}

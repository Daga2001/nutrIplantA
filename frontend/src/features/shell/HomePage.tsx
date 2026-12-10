/** W-00a Inicio del investigador y W-00b Inicio del administrador. */
import { useLocation } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { Icon } from '../auth/LoginPage'

export function greeting(date: Date) {
  const hour = date.getHours()
  if (hour < 12) return 'Buenos días'
  if (hour < 19) return 'Buenas tardes'
  return 'Buenas noches'
}

const LEAD = {
  INVESTIGADOR: 'Banco de fotos para entrenar el modelo y diagnósticos de todas las fincas.',
  ADMIN: 'Aquí aprueba cuentas, controla el acceso a los datos de diagnósticos y configura la seguridad de la plataforma.',
} as const

export default function HomePage() {
  const { user } = useAuth()
  const location = useLocation()
  const welcome = (location.state as { welcome?: string } | null)?.welcome
  if (!user) return null
  const firstName = user.full_name.split(' ')[0]
  const lead = user.role === 'ADMIN' ? LEAD.ADMIN : LEAD.INVESTIGADOR
  return (
    <>
      {welcome && (
        <div className="note ok" role="status">
          <Icon>check_circle</Icon>
          <span>{welcome}</span>
        </div>
      )}
      <div className="col tight">
        <h1 className="h big">
          {greeting(new Date())}, {firstName}
        </h1>
        <p className="lead">{lead}</p>
      </div>
    </>
  )
}

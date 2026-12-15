/** W-00a Inicio del investigador y W-00b Inicio del administrador. */
import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { Icon } from '../auth/LoginPage'
import '../dataset/dataset.css'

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
      {user.role === 'INVESTIGADOR' && (
        <>
          <Link className="btn wbtn" to="/dataset/cargar" style={{ alignSelf: 'flex-start' }}>
            <Icon>add_photo_alternate</Icon>
            Cargar imágenes
          </Link>
          <div className="wgrid">
            <div className="list">
              <Link className="it" to="/dataset">
                <span className="lead-ic">
                  <Icon>photo_library</Icon>
                </span>
                <span className="grow">
                  <span className="t">Dataset de entrenamiento</span>
                  <span className="s">Las fotos de hojas con las que se entrena el modelo</span>
                </span>
                <Icon>chevron_right</Icon>
              </Link>
            </div>
          </div>
          <div className="note gry" style={{ maxWidth: 760 }}>
            <Icon>event</Icon>
            <span>
              Cargue las fotos el mismo día de la salida de campo: la muestra guarda la fecha de carga, no la de la
              toma.
            </span>
          </div>
        </>
      )}
      {user.role === 'ADMIN' && (
        <div className="wgrid">
          <div className="list">
            <Link className="it" to="/admin/cuentas">
              <span className="lead-ic">
                <Icon>how_to_reg</Icon>
              </span>
              <span className="grow">
                <span className="t">Cuentas por aprobar</span>
                <span className="s">Investigadores recién registrados</span>
              </span>
              <Icon>chevron_right</Icon>
            </Link>
          </div>
        </div>
      )}
    </>
  )
}

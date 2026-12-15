/**
 * HU_NTP_03 · W-03 «Recuperar el acceso» y W-03b «Revise su correo».
 * El camino del código del administrador (A2 a A4) queda para después: solo se
 * muestra a quién escribirle.
 */
import { FormEvent, useState } from 'react'
import { Link } from 'react-router-dom'
import { authApi } from '../../../services/api'
import { Icon, Tip } from '../LoginPage'
import Brand from './Brand'
import { RECOVERY, errorOf } from './texts'
import '../registration.css'
import '../session-screens.css'

export function checkIdentifier(typed: string): string | null {
  if (!typed) return RECOVERY.identifierMissing
  if (typed.includes('@') && (typed.length > 100 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(typed))) return RECOVERY.emailFormat
  return null
}

export default function RecoverPage() {
  const [identifier, setIdentifier] = useState('')
  const [fieldError, setFieldError] = useState('')
  const [problem, setProblem] = useState('')
  const [sent, setSent] = useState<{ to: string; message: string } | null>(null)
  const [busy, setBusy] = useState(false)

  async function send(typed: string) {
    setBusy(true)
    setProblem('')
    try {
      const { data } = await authApi.recoverRequest(typed)
      setSent({ to: typed, message: data.message || RECOVERY.sent })
    } catch (error) {
      const body = errorOf(error)
      if (body.fields?.identificador) {
        setSent(null)
        setFieldError(body.fields.identificador)
      } else setProblem(body.message || RECOVERY.failed)
    } finally {
      setBusy(false)
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    const typed = identifier.trim()
    const error = checkIdentifier(typed)
    setFieldError(error ?? '')
    if (!error) await send(typed)
  }

  if (sent)
    return (
      <div className="registration">
        <main className="auth finished-layout">
          <div className="authc finished">
            <Brand />
            <span className="pending-icon">
              <Icon>mark_email_read</Icon>
            </span>
            <h1 className="h">Revise su correo</h1>
            <p className="pending-message" role="status">{sent.message}</p>
            {problem && (
              <div className="note red" role="alert">
                <Icon>error</Icon>
                <span>{problem}</span>
              </div>
            )}
            <div className="note sky" role="note">
              <Icon>info</Icon>
              <span>
                El enlace sirve una sola vez y vence en 30 minutos. Si se vence, verá: "{RECOVERY.linkInvalid}"
              </span>
            </div>
            <Link className="btn wbtn" to="/login">
              Volver a iniciar sesión
            </Link>
            <button className="btn out wbtn" type="button" disabled={busy} onClick={() => send(sent.to)}>
              Enviar otro enlace
            </button>
          </div>
        </main>
      </div>
    )

  return (
    <div className="registration">
      <main className="auth">
        <div className="authc narrow">
          <Link className="back-w" to="/login">
            <Icon>arrow_back</Icon>
            Iniciar sesión
          </Link>
          <div className="col tight">
            <h1 className="h big">Recuperar el acceso</h1>
            <p className="lead">
              Si olvidó su contraseña, puede crear una nueva. Cómo hacerlo depende de si registró un correo.
            </p>
          </div>
          <form className="card col roomy" onSubmit={submit} noValidate aria-busy={busy}>
            <h2 className="h2">Si registró un correo</h2>
            <p>Le enviamos al correo de su cuenta un enlace para crear una contraseña nueva.</p>
            {problem && (
              <div className="note red" role="alert">
                <Icon>error</Icon>
                <span>{problem}</span>
              </div>
            )}
            <div className="fld">
              <div className="lt">
                <label htmlFor="identificador">Usuario o correo</label>
                <Tip label="Usuario o correo">Su nombre de usuario o el correo que registró. Ejemplo: ana.rojas</Tip>
              </div>
              <input
                id="identificador"
                className={`inp ${fieldError ? 'bad' : ''}`}
                value={identifier}
                maxLength={100}
                autoComplete="username"
                autoCapitalize="none"
                spellCheck={false}
                aria-invalid={!!fieldError}
                aria-describedby={fieldError ? 'identificador-error' : undefined}
                onChange={(e) => setIdentifier(e.target.value)}
              />
              {fieldError && (
                <p className="err" id="identificador-error" role="alert">
                  <Icon>error</Icon>
                  {fieldError}
                </p>
              )}
            </div>
            <button className="btn" type="submit" disabled={busy}>
              Enviar enlace al correo
            </button>
            <Link className="btn txt" to="/login">
              Cancelar
            </Link>
          </form>
          <section className="card col roomy" aria-labelledby="sin-correo">
            <h2 className="h2" id="sin-correo">Si no registró un correo</h2>
            <p>
              Un administrador de NutrI-PlantA le ayuda. Escríbale un correo; puede enviarlo desde el correo de un
              familiar o de un conocido.
            </p>
            <p className="lbl">Escriba a:</p>
            <p>
              <b>oitel@correounivalle.edu.co</b>
            </p>
            <p className="row2 sm">
              <Icon>schedule</Icon>Correo provisional, por definir
            </p>
            <p className="lbl">En el correo escriba:</p>
            <ul>
              <li>Su nombre completo.</li>
              <li>Su nombre de usuario.</li>
              <li>Su rol: investigador.</li>
            </ul>
            <p>El administrador revisa los datos y le responde a ese mismo correo.</p>
          </section>
        </div>
      </main>
    </div>
  )
}

/**
 * HU_NTP_03 · W-04 «Crear contraseña nueva» y su versión para el celular (M-03c),
 * más el enlace vencido (M-03d). La abre el enlace del correo: /restablecer-contrasena#token=…
 */
import { FormEvent, ReactNode, useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { authApi, type RecoveryAccount } from '../../../services/api'
import { Icon, Tip } from '../LoginPage'
import Brand from './Brand'
import { RECOVERY, errorOf, passwordRules } from './texts'
import '../registration.css'
import '../session-screens.css'

type Stage = 'checking' | 'invalid' | 'form' | 'done'

function readToken(): string {
  const hash = new URLSearchParams(window.location.hash.replace(/^#/, ''))
  return hash.get('token') ?? ''
}

function Rules({ entries }: { entries: [string, boolean][] }) {
  return (
    <div className="rules" aria-live="polite">
      {entries.map(([text, ok]) => (
        <p className={`rule ${ok ? 'ok' : ''}`} key={text}>
          <Icon>{ok ? 'check_circle' : 'radio_button_unchecked'}</Icon>
          {text}
        </p>
      ))}
    </div>
  )
}

function Shell({ children }: { children: ReactNode }) {
  return (
    <div className="registration">
      <main className="auth finished-layout">
        <div className="authc finished">
          <Brand />
          {children}
        </div>
      </main>
    </div>
  )
}

export default function ResetPasswordPage() {
  const navigate = useNavigate()
  const token = useRef(readToken())
  const [stage, setStage] = useState<Stage>('checking')
  const [account, setAccount] = useState<RecoveryAccount | null>(null)
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [visible, setVisible] = useState({ password: false, confirmation: false })
  const [errors, setErrors] = useState<{ password?: string; confirmacion?: string }>({})
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    // El token no se queda en la barra de direcciones ni en el historial.
    if (window.location.hash) window.history.replaceState(null, '', window.location.pathname)
    if (!token.current) {
      setStage('invalid')
      return
    }
    let active = true
    authApi
      .recoverCheck(token.current)
      .then(({ data }) => {
        if (!active) return
        setAccount(data)
        setStage('form')
      })
      .catch((error) => {
        if (!active) return
        const body = errorOf(error)
        if (body.status === 410) setStage('invalid')
        else {
          setProblem(body.message || RECOVERY.failed)
          setStage('invalid')
        }
      })
    return () => {
      active = false
    }
  }, [])

  const rules = passwordRules(password)
  const app = account?.plataforma === 'app'

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    setProblem('')
    const next: { password?: string; confirmacion?: string } = {}
    if (rules.some(([, ok]) => !ok)) next.password = RECOVERY.passwordRules
    if (password !== confirmation) next.confirmacion = RECOVERY.mismatch
    setErrors(next)
    if (next.password || next.confirmacion) return
    setBusy(true)
    try {
      const { data } = await authApi.recoverReset(token.current, password, confirmation)
      setPassword('')
      setConfirmation('')
      if (data.plataforma === 'web') {
        navigate('/login', { replace: true, state: { farewell: data.message || RECOVERY.done } })
        return
      }
      setAccount(data)
      setStage('done')
    } catch (error) {
      const body = errorOf(error)
      if (body.status === 410) setStage('invalid')
      else if (body.fields) setErrors(body.fields)
      else setProblem(body.message || RECOVERY.failed)
    } finally {
      setBusy(false)
    }
  }

  const field = (name: 'password' | 'confirmation', value: string, set: (v: string) => void) => (
    <div className="pw">
      <input
        id={name}
        className={`inp ${errors[name === 'password' ? 'password' : 'confirmacion'] ? 'bad' : ''}`}
        type={visible[name] ? 'text' : 'password'}
        value={value}
        maxLength={64}
        autoComplete="new-password"
        aria-invalid={!!errors[name === 'password' ? 'password' : 'confirmacion']}
        aria-describedby={errors[name === 'password' ? 'password' : 'confirmacion'] ? `${name}-error` : undefined}
        onChange={(e) => set(e.target.value)}
      />
      <button
        type="button"
        className="eye"
        aria-label={`${visible[name] ? 'Ocultar' : 'Mostrar'} ${name === 'password' ? 'contraseña' : 'confirmación'}`}
        onClick={() => setVisible((v) => ({ ...v, [name]: !v[name] }))}
      >
        <Icon>{visible[name] ? 'visibility_off' : 'visibility'}</Icon>
        {visible[name] ? 'Ocultar' : 'Mostrar'}
      </button>
    </div>
  )

  if (stage === 'checking')
    return (
      <Shell>
        <div aria-busy="true" />
      </Shell>
    )

  if (stage === 'invalid')
    return (
      <Shell>
        <span className="pending-icon">
          <Icon>link_off</Icon>
        </span>
        <h1 className="h">Este enlace ya no sirve</h1>
        <div className="note red" role="alert">
          <Icon>error</Icon>
          <span>{problem || RECOVERY.linkInvalid}</span>
        </div>
        <p className="pending-message">Cada enlace se puede usar una sola vez y dura 30 minutos.</p>
        <Link className="btn wbtn" to="/recuperar">
          Pedir un enlace nuevo
        </Link>
        <Link className="btn out wbtn" to="/login">
          Volver a iniciar sesión
        </Link>
      </Shell>
    )

  if (stage === 'done')
    return (
      <Shell>
        <span className="pending-icon">
          <Icon>check_circle</Icon>
        </span>
        <div className="note ok" role="status">
          <Icon>check_circle</Icon>
          <span>{account?.message || RECOVERY.done}</span>
        </div>
        <p className="pending-message">Vuelva a la app e inicie sesión con la contraseña nueva.</p>
      </Shell>
    )

  return (
    <div className="registration">
      <main className="auth">
        <div className="authc narrow">
          <Brand />
          <div className="col tight">
            <h1 className="h big">Crear contraseña nueva</h1>
            <p className="lead">Para la cuenta {account?.cuenta}</p>
          </div>
          <form className="card col roomy" onSubmit={submit} noValidate aria-busy={busy}>
            {app && (
              <div className="note sky" role="note">
                <Icon>public</Icon>
                <span>Esta página se abrió en el navegador del celular desde el enlace del correo.</span>
              </div>
            )}
            {problem && (
              <div className="note red" role="alert">
                <Icon>error</Icon>
                <span>{problem}</span>
              </div>
            )}
            <div className="fld">
              <div className="lt">
                <label htmlFor="password">Nueva contraseña</label>
                <Tip label="Nueva contraseña">
                  {app ? (
                    <>
                      <b>Para qué sirve:</b> proteger su cuenta para que nadie más entre. <b>Qué acepta:</b> de 8 a 64
                      caracteres, con una mayúscula, una minúscula, un número y un carácter especial.{' '}
                      <b>Ejemplo:</b> Uva-Isabella7 (invente una suya).
                    </>
                  ) : (
                    'Entre 8 y 64 caracteres, con mayúscula, minúscula, número y un carácter especial.'
                  )}
                </Tip>
              </div>
              {field('password', password, setPassword)}
              <Rules entries={rules} />
              {errors.password && (
                <p className="err" id="password-error" role="alert">
                  <Icon>error</Icon>
                  {errors.password}
                </p>
              )}
            </div>
            <div className="fld">
              <div className="lt">
                <label htmlFor="confirmation">Confirmar contraseña</label>
                <Tip label="Confirmar contraseña">
                  {app ? (
                    <>
                      <b>Para qué sirve:</b> comprobar que escribió bien la contraseña. <b>Qué acepta:</b> exactamente
                      la misma contraseña del campo anterior. <b>Ejemplo:</b> si arriba escribió Uva-Isabella7, aquí
                      también.
                    </>
                  ) : (
                    'Escriba otra vez la misma contraseña, para comprobar que quedó bien.'
                  )}
                </Tip>
              </div>
              {field('confirmation', confirmation, setConfirmation)}
              {app && <p className="sm">Escriba otra vez la misma contraseña, para comprobar que quedó bien.</p>}
              {errors.confirmacion && (
                <p className="err" id="confirmation-error" role="alert">
                  <Icon>error</Icon>
                  {errors.confirmacion}
                </p>
              )}
            </div>
            <p className="sm">
              {app
                ? 'Al guardar, se cerrará su sesión en los demás celulares y le enviaremos un correo avisando del cambio. Después, vuelva a la app e inicie sesión con la contraseña nueva.'
                : 'Al guardar se cierran sus sesiones abiertas y le enviamos un correo avisando del cambio.'}
            </p>
            <button className="btn" type="submit" disabled={busy}>
              Guardar contraseña
            </button>
          </form>
        </div>
      </main>
    </div>
  )
}

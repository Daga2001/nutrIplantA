/**
 * HU_NTP_02 en la web: W-01 Inicio de sesión, W-01b Cuenta pendiente,
 * bloqueo de 15 minutos (A3) y W-01c Segundo paso (A2).
 * Los textos son los del backlog; si el backlog no los define, los del prototipo.
 */
import { FormEvent, ReactNode, useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import axios from 'axios'
import { authApi, type SecondStepBody, type SecondStepMethod } from '../../services/api'
import { useAuth } from '../../context/AuthContext'
import type { AuthenticatedBody } from './session'
import './registration.css'
import './session-screens.css'

export const MSG = {
  missing: 'Debe ingresar el correo electrónico y la contraseña.',
  emailFormat: 'El correo electrónico no tiene un formato válido.',
  unexpected: 'No fue posible iniciar sesión. Intente nuevamente.',
  lockedNext: 'Si no recuerda la contraseña, puede crear una nueva ahora mismo.',
}

type Problem =
  | { kind: 'invalid'; message: string; hint?: string }
  | { kind: 'pending'; message: string; note?: string }
  | { kind: 'locked'; message: string; retryAt?: Date }
  | { kind: 'plain'; message: string }

interface ErrorBody {
  error?: string
  message?: string
  hint?: string
  note?: string
  retry_at?: string
  retry_after?: number
}

function errorBody(error: unknown): ErrorBody | undefined {
  return axios.isAxiosError(error) ? (error.response?.data as ErrorBody | undefined) : undefined
}

export function Icon({ children, filled = false }: { children: string; filled?: boolean }) {
  return (
    <span className={filled ? 'ic f' : 'ic'} aria-hidden="true">
      {children}
    </span>
  )
}

export function Tip({ label, children }: { label: string; children: ReactNode }) {
  const id = `${label.replace(/\W+/g, '-').toLowerCase()}-help`
  return (
    <span className="tip">
      <button type="button" aria-label={`Ayuda sobre: ${label}`} aria-describedby={id}>
        <Icon>info</Icon>
      </button>
      <span role="tooltip" id={id}>
        {children}
      </span>
    </span>
  )
}

/** «9:47 a. m.», como en M-01c. */
export function formatRetryTime(date: Date) {
  return new Intl.DateTimeFormat('es-CO', { hour: 'numeric', minute: '2-digit' }).format(date)
}

export default function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const { completeLogin } = useAuth()
  const farewell = (location.state as { farewell?: string } | null)?.farewell
  const [identifier, setIdentifier] = useState('')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const [identifierError, setIdentifierError] = useState('')
  const [problem, setProblem] = useState<Problem | null>(null)
  const [busy, setBusy] = useState(false)
  const [challenge, setChallenge] = useState<SecondStepBody | null>(null)

  function finish(body: AuthenticatedBody) {
    completeLogin(body)
    setPassword('')
    navigate('/inicio', { replace: true, state: { welcome: body.message } })
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    setIdentifierError('')
    setProblem(null)
    const typed = identifier.trim()
    if (!typed || !password) {
      setProblem({ kind: 'plain', message: MSG.missing })
      return
    }
    if (typed.includes('@') && (typed.length > 100 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(typed))) {
      setIdentifierError(MSG.emailFormat)
      return
    }
    setBusy(true)
    try {
      const { data } = await authApi.login(typed, password, remember)
      if (data.status === 'second_step_required') {
        setChallenge(data)
        setPassword('')
      } else {
        finish(data)
      }
    } catch (error) {
      const body = errorBody(error)
      const message = body?.message || MSG.unexpected
      if (body?.error === 'invalid_credentials') setProblem({ kind: 'invalid', message, hint: body.hint })
      else if (body?.error === 'account_pending') setProblem({ kind: 'pending', message, note: body.note })
      else if (body?.error === 'login_locked')
        setProblem({ kind: 'locked', message, retryAt: body.retry_at ? new Date(body.retry_at) : undefined })
      else if (body?.error === 'email_format') setIdentifierError(message)
      else setProblem({ kind: 'plain', message })
    } finally {
      setBusy(false)
    }
  }

  if (challenge)
    return (
      <SecondStep
        challenge={challenge}
        onDone={finish}
        onRestart={(message) => {
          setChallenge(null)
          if (message) setProblem({ kind: 'plain', message })
        }}
      />
    )

  return (
    <div className="registration">
      <main className="auth">
        <div className="authc">
          <div className="col tight">
            <h1 className="h big">Iniciar sesión</h1>
            <p className="lead">Plataforma web para investigadores y administradores. Use su usuario o su correo.</p>
          </div>
          <form className="card col roomy" onSubmit={submit} noValidate aria-busy={busy}>
            {farewell && !problem && (
              <div className="note ok" role="status">
                <Icon>check_circle</Icon>
                <span>{farewell}</span>
              </div>
            )}
            {problem?.kind === 'invalid' && (
              <div className="note red" role="alert">
                <Icon>error</Icon>
                <span>
                  {problem.message}
                  {problem.hint && <span className="detail">{problem.hint}</span>}
                </span>
              </div>
            )}
            {problem?.kind === 'pending' && (
              <>
                <div className="note sky" role="alert">
                  <Icon>hourglass_top</Icon>
                  <span>{problem.message}</span>
                </div>
                {problem.note && (
                  <div className="note amb" role="note">
                    <Icon filled>mark_email_unread</Icon>
                    <span>{problem.note}</span>
                  </div>
                )}
              </>
            )}
            {problem?.kind === 'locked' && (
              <div className="note red" role="alert">
                <Icon>lock_clock</Icon>
                <span>{problem.message}</span>
              </div>
            )}
            {problem?.kind === 'plain' && (
              <div className="note red" role="alert">
                <Icon>error</Icon>
                <span>{problem.message}</span>
              </div>
            )}
            <div className="fld">
              <div className="lt">
                <label htmlFor="identifier">Usuario o correo</label>
                <Tip label="Usuario o correo">
                  <b>Para qué sirve:</b> saber quién es usted. <b>Qué acepta:</b> su nombre de usuario o, si lo
                  registró, su correo electrónico. <b>Ejemplo:</b> ana.rojas
                </Tip>
              </div>
              <input
                id="identifier"
                className={`inp ${identifierError ? 'bad' : ''}`}
                value={identifier}
                maxLength={100}
                autoComplete="username"
                autoCapitalize="none"
                spellCheck={false}
                aria-invalid={!!identifierError}
                aria-describedby={identifierError ? 'identifier-error' : undefined}
                onChange={(e) => setIdentifier(e.target.value)}
              />
              {identifierError && (
                <p className="err" id="identifier-error" role="alert">
                  <Icon>error</Icon>
                  {identifierError}
                </p>
              )}
            </div>
            <div className="fld">
              <div className="lt">
                <label htmlFor="password">Contraseña</label>
                <Tip label="Contraseña">
                  <b>Para qué sirve:</b> proteger su cuenta. <b>Qué acepta:</b> la contraseña que eligió al
                  registrarse; las mayúsculas y minúsculas cuentan. <b>Ejemplo:</b> Investiga2026!
                </Tip>
              </div>
              <div className="pw">
                <input
                  id="password"
                  className="inp"
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  maxLength={64}
                  autoComplete="current-password"
                  onChange={(e) => setPassword(e.target.value)}
                />
                <button
                  type="button"
                  className="eye"
                  aria-label={`${showPassword ? 'Ocultar' : 'Mostrar'} contraseña`}
                  onClick={() => setShowPassword((v) => !v)}
                >
                  <Icon>{showPassword ? 'visibility_off' : 'visibility'}</Icon>
                  {showPassword ? 'Ocultar' : 'Mostrar'}
                </button>
              </div>
            </div>
            {problem?.kind === 'locked' && (
              <div className="col lock-box">
                {problem.retryAt && (
                  <p className="row2 lock-time">
                    <Icon>schedule</Icon>Podrá intentar a las {formatRetryTime(problem.retryAt)}
                  </p>
                )}
                <p className="sm">{MSG.lockedNext}</p>
                <Link className="btn out" to="/recuperar">
                  Crear una contraseña nueva
                </Link>
              </div>
            )}
            <label className="chk">
              <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />
              <span>Recordarme</span>
            </label>
            <button className="btn" type="submit" disabled={busy}>
              {busy ? 'Entrando…' : 'Iniciar sesión'}
            </button>
            <Link className="btn txt" to="/recuperar">
              ¿Olvidó su contraseña?
            </Link>
          </form>
          <div className="row2 center">
            <p className="lead">¿Es investigador y no tiene cuenta?</p>
            <Link className="btn out wbtn" to="/register">
              Registrarme
            </Link>
          </div>
          <p className="sm center">Agricultores y supervisores: use la app del celular.</p>
        </div>
      </main>
    </div>
  )
}

const METHOD_LABEL: Record<SecondStepMethod, string> = {
  email: 'Correo electrónico',
  sms: 'Mensaje de texto (SMS)',
  totp: 'App de códigos',
}

function methodDetail(method: SecondStepMethod, destination: string | null) {
  if (method === 'sms') return `Celular terminado en ${destination ?? ''}`
  if (method === 'totp') return 'Google Authenticator u otra app gratuita'
  return destination ?? ''
}

export function SecondStep({
  challenge,
  onDone,
  onRestart,
}: {
  challenge: SecondStepBody
  onDone: (body: AuthenticatedBody) => void
  onRestart: (message?: string) => void
}) {
  const [method, setMethod] = useState<SecondStepMethod>(challenge.default_method)
  const [code, setCode] = useState('')
  const [sent, setSent] = useState<Partial<Record<SecondStepMethod, boolean>>>({})
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null)
  const [wait, setWait] = useState(0)
  const [busy, setBusy] = useState(false)
  const timer = useRef<number | null>(null)

  useEffect(() => () => {
    if (timer.current) window.clearInterval(timer.current)
  }, [])

  function startCountdown(seconds: number) {
    setWait(seconds)
    if (timer.current) window.clearInterval(timer.current)
    timer.current = window.setInterval(() => {
      setWait((left) => {
        if (left <= 1 && timer.current) window.clearInterval(timer.current)
        return Math.max(0, left - 1)
      })
    }, 1000)
  }

  function handleError(error: unknown) {
    const body = errorBody(error)
    if (body?.error === 'challenge_expired') {
      onRestart(body.message || MSG.unexpected)
      return
    }
    if (body?.error === 'resend_too_soon' && body.retry_after) startCountdown(body.retry_after)
    setNotice({ ok: false, text: body?.message || MSG.unexpected })
  }

  async function send() {
    if (busy || method === 'totp') return
    setBusy(true)
    setNotice(null)
    try {
      const { data } = await authApi.sendCode(challenge.challenge_id, method)
      setSent((previous) => ({ ...previous, [method]: true }))
      setNotice({ ok: true, text: data.message })
      startCountdown(data.resend_after)
    } catch (error) {
      handleError(error)
    } finally {
      setBusy(false)
    }
  }

  async function verify(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    setBusy(true)
    setNotice(null)
    try {
      const { data } = await authApi.verifyCode(challenge.challenge_id, method, code.trim())
      onDone(data)
    } catch (error) {
      handleError(error)
      setCode('')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="registration">
      <main className="auth">
        <div className="authc narrow">
          <button type="button" className="back-w as-link" onClick={() => onRestart()}>
            <Icon>arrow_back</Icon>Iniciar sesión
          </button>
          <div className="col tight">
            <h1 className="h big">Confirme que es usted</h1>
            <p className="lead">Para proteger su cuenta, escriba un código de 6 números.</p>
          </div>
          <form className="card col roomy" onSubmit={verify} noValidate aria-busy={busy}>
            {notice && (
              <div className={`note ${notice.ok ? 'ok' : 'red'}`} role={notice.ok ? 'status' : 'alert'}>
                <Icon>{notice.ok ? 'check_circle' : 'error'}</Icon>
                <span>{notice.text}</span>
              </div>
            )}
            <fieldset className="fld bare">
              <legend className="lbl">
                ¿Cómo quiere recibir el código?
                <Tip label="Cómo recibir el código">
                  <b>Para qué sirve:</b> elegir por dónde le llega el código. <b>Qué acepta:</b> correo, mensaje de
                  texto o una app de códigos. Solo aparecen las que configuró en Mi perfil. <b>Ejemplo:</b> la app de
                  códigos sirve aunque no tenga correo ni celular.
                </Tip>
              </legend>
              <div className="opts">
                {challenge.methods.map((option) => (
                  <label key={option.method} className={`opt ${method === option.method ? 'on' : ''}`}>
                    <input
                      type="radio"
                      name="method"
                      value={option.method}
                      checked={method === option.method}
                      onChange={() => {
                        setMethod(option.method)
                        setNotice(null)
                        setCode('')
                      }}
                    />
                    <span className="dot" aria-hidden="true" />
                    <span>
                      {METHOD_LABEL[option.method]}
                      <span className="sub">{methodDetail(option.method, option.destination)}</span>
                    </span>
                  </label>
                ))}
              </div>
            </fieldset>
            <p className="sm">Solo aparecen las formas que usted configuró en Mi perfil.</p>
            {method !== 'totp' && !sent[method] && (
              <button type="button" className="btn out wbtn start" onClick={send} disabled={busy}>
                <Icon>send</Icon>Enviar código
              </button>
            )}
            <div className="fld">
              <div className="lt">
                <label htmlFor="code">Código de verificación</label>
                <Tip label="Código de verificación">
                  Los 6 números que le llegaron o que muestra la app. Por correo o SMS vencen en 5 minutos; en la app
                  cambian cada 30 segundos.
                </Tip>
              </div>
              <input
                id="code"
                className="inp num code"
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                value={code}
                aria-describedby="code-help"
                onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
              />
              <p className="help" id="code-help">
                Tiene 6 números. Si eligió la app de códigos, copie el que muestra para NutrI-PlantA.
              </p>
            </div>
            <div className="row2 wrap">
              <button className="btn wbtn" type="submit" disabled={busy || code.length !== 6}>
                Verificar y entrar
              </button>
              {method !== 'totp' && sent[method] && (
                <button type="button" className="btn txt wbtn" onClick={send} disabled={busy || wait > 0}>
                  {wait > 0 ? `Reenviar código (${wait} s)` : 'Reenviar código'}
                </button>
              )}
            </div>
          </form>
        </div>
      </main>
    </div>
  )
}

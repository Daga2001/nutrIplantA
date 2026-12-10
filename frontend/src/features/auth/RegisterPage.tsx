import { FormEvent, ReactNode, useState } from 'react'
import { Link } from 'react-router-dom'
import axios from 'axios'
import { authApi } from '../../services/api'
import './registration.css'
import { useUsernameAvailability } from './useUsernameAvailability'

const required = 'Todos los campos obligatorios deben ser diligenciados.'
const pending =
  'Su cuenta fue registrada y está pendiente de aprobación. Le avisaremos por correo cuando un administrador la apruebe.'
const failure = 'No fue posible completar el registro. Intente nuevamente.'
type FieldName =
  'full_name' | 'username' | 'password' | 'confirm_password' | 'email'

function Icon({ children, filled = false }: { children: string; filled?: boolean }) {
  return (
    <span className={filled ? 'ic f' : 'ic'} aria-hidden="true">
      {children}
    </span>
  )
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
function Field({
  name,
  title,
  help,
  error,
  children,
}: {
  name: string
  title: string
  help: ReactNode
  error?: string
  children: ReactNode
}) {
  return (
    <div className="fld">
      <div className="lt">
        <label htmlFor={name}>
          {name === 'email' ? (
            <>
              Correo electrónico{' '}
              <span className="opt-t">(opcional, recomendado)</span>
            </>
          ) : (
            title
          )}
        </label>
        <span className="tip">
          <button type="button" aria-label={`Ayuda sobre: ${name === 'email' ? 'Correo electrónico' : title}`} aria-describedby={`${name}-help`}>
            <Icon>info</Icon>
          </button>
          <span role="tooltip" id={`${name}-help`}>{help}</span>
        </span>
      </div>
      {children}
      {error && (
        <p className="err" id={`${name}-error`} role="alert">
          <Icon>error</Icon>
          {error}
        </p>
      )}
    </div>
  )
}

export default function ResearcherRegistration() {
  const [form, setForm] = useState({
    full_name: '',
    username: '',
    password: '',
    confirm_password: '',
    email: '',
  })
  const [consent, setConsent] = useState(false)
  const [visible, setVisible] = useState<Record<string, boolean>>({})
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [completed, setCompleted] = useState<{ email: string } | null>(null)
  const availability = useUsernameAvailability(form.username)
  const fieldErrors: Record<string, string | undefined> = {
    ...errors,
    username: errors.username || (availability.available === false
      ? 'Ese nombre de usuario ya lo tiene otra persona. Pruebe con otro, por ejemplo carlos.ramirez.'
      : undefined),
  }
  const passwordLength = [...form.password].length
  const passwordRules: [string, boolean][] = [
    [
      'Entre 8 y 64 caracteres',
      passwordLength >= 8 && passwordLength <= 64,
    ],
    [
      'Una mayúscula y una minúscula',
      /[A-Z]/.test(form.password) && /[a-z]/.test(form.password),
    ],
    ['Un número', /[0-9]/.test(form.password)],
    [
      'Un carácter especial, como ! o #',
      /[^\p{L}\p{N}\s]/u.test(form.password),
    ],
  ]
  const input = (name: FieldName, type = 'text') => (
    <input
      id={name}
      name={name}
      className={`inp ${fieldErrors[name] ? 'bad' : ''}`}
      type={type}
      value={form[name]}
      onChange={(e) => {
        setForm((p) => ({ ...p, [name]: e.target.value }))
        if (name === 'username') {
          setErrors((previous) => { const next = { ...previous }; delete next.username; return next })
          if (message === errors.username) setMessage('')
        }
      }}
      aria-invalid={!!fieldErrors[name]}
      aria-describedby={fieldErrors[name] ? `${name}-error` : undefined}
      autoCapitalize={name === 'username' ? 'none' : undefined}
      autoComplete={
        name === 'password' || name === 'confirm_password'
          ? 'new-password'
          : name === 'username'
            ? 'username'
            : name === 'email'
              ? 'email'
              : 'name'
      }
    />
  )
  const password = (name: 'password' | 'confirm_password') => (
    <div className="pw">
      {input(name, visible[name] ? 'text' : 'password')}
      <button
        type="button"
        className="eye"
        aria-label={`${visible[name] ? 'Ocultar' : 'Mostrar'} ${name === 'password' ? 'contraseña' : 'confirmación'}`}
        onClick={() => setVisible((p) => ({ ...p, [name]: !p[name] }))}
      >
        <Icon>{visible[name] ? 'visibility_off' : 'visibility'}</Icon>
        {visible[name] ? 'Ocultar' : 'Mostrar'}
      </button>
    </div>
  )
  async function submit(e: FormEvent) {
    e.preventDefault()
    if (busy) return
    const next: Record<string, string> = {}
    if (form.full_name.trim().length < 3 || form.full_name.trim().length > 100)
      next.full_name = 'Escriba su nombre completo, entre 3 y 100 caracteres.'
    if (!/^[A-Za-z0-9._]{4,20}$/.test(form.username))
      next.username =
        'El nombre de usuario solo puede tener letras sin tilde, números, punto y guion bajo, sin espacios.'
    if (passwordRules.some(([, ok]) => !ok))
      next.password =
        'La contraseña no cumple los requisitos mínimos de seguridad.'
    if (form.password !== form.confirm_password || !form.confirm_password)
      next.confirm_password = 'Las contraseñas no coinciden.'
    if (
      form.email &&
      (form.email.length > 100 ||
        !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email))
    )
      next.email = 'El correo electrónico ingresado no tiene un formato válido.'
    if (!consent)
      next.policy_accepted =
        'Debe aceptar la política de tratamiento de datos personales para registrarse.'
    setErrors(next)
    setMessage(
      Object.values(form)
        .slice(0, 4)
        .some((v) => !v.trim())
        ? required
        : '',
    )
    if (Object.keys(next).length) return
    setBusy(true)
    try {
      await authApi.register({
        ...form,
        email: form.email || null,
        full_name: form.full_name.trim(),
        role: 'INVESTIGADOR',
        policy_accepted: true,
      })
      setCompleted({ email: form.email })
      // Never retain credentials after successful creation.
      setForm((p) => ({ ...p, password: '', confirm_password: '' }))
    } catch (error: unknown) {
      const data = axios.isAxiosError(error)
        ? (error.response?.data as
            { fields?: Record<string, string>; message?: string } | undefined)
        : undefined
      const fields = { ...data?.fields }
      let nextMessage = data?.message || failure
      if (axios.isAxiosError(error) && error.response?.status === 409 && fields.username) {
        const duplicate = fields.username
        if (!availability.markTaken()) {
          delete fields.username
          if (nextMessage === duplicate) nextMessage = ''
        }
      }
      setErrors(fields)
      setMessage(nextMessage)
    } finally {
      setBusy(false)
    }
  }
  if (completed)
    return (
      <div className="registration">
        <main className="auth finished-layout">
          <div className="authc finished">
            <p className="brand">
              <span className="logo" role="img" aria-label="NutrI-PlantA">
                <span aria-hidden="true">
                  N<span className="lu">u<svg className="lv" viewBox="0 0 100 90" aria-hidden="true">
                    <path fill="#0B6138" d="M50 88C22 80 2 52 4 4C34 12 56 44 50 88Z" />
                    <path fill="#2E9E5E" d="M50 88C78 80 98 52 96 4C66 12 44 44 50 88Z" />
                  </svg></span>trI-PlantA
                </span>
              </span>
            </p>
            <span className="pending-icon">
              <Icon>hourglass_top</Icon>
            </span>
            <h1 className="h">Su cuenta fue registrada</h1>
            <p className="pending-message">{completed.email ? pending : 'Su cuenta fue registrada y está pendiente de aprobación. Si registró un correo, le avisaremos allí cuando un administrador la apruebe.'}</p>
            {!completed.email && (
              <div className="note sky" role="note">
                <Icon>info</Icon>
                <span>
                  <b>¿No registró un correo?</b> No le llegará ningún aviso.
                  Intente iniciar sesión más tarde: cuando la cuenta esté
                  aprobada, la plataforma lo dejará entrar.
                </span>
              </div>
            )}
            <Link className="btn wbtn" to="/login">
              Volver a iniciar sesión
            </Link>
          </div>
        </main>
      </div>
    )
  return (
    <div className="registration">
      <main className="auth">
        <div className="authc">
          <Link className="back-w" to="/login">
            <Icon>arrow_back</Icon>Iniciar sesión
          </Link>
          <div className="intro">
            <h1 className="h">Registro de investigador</h1>
            <p className="lead">
              Su cuenta quedará pendiente hasta que un administrador la apruebe.
              Solo el correo es opcional.
            </p>
          </div>
          <form className="card" onSubmit={submit} noValidate aria-busy={busy}>
            {message && (
              <div className="note red" role="alert">
                {message}
              </div>
            )}
            <Field
              name="full_name"
              title="Nombre completo"
              help="Su nombre y sus apellidos, como aparecerán en la plataforma."
              error={errors.full_name}
            >
              {input('full_name')}
            </Field>
            <Field
              name="username"
              title="Nombre de usuario"
              help={<><b>Para qué sirve:</b> entrar a la plataforma. <b>Qué acepta:</b> de 4 a 20 caracteres: letras sin tilde, números, punto (.) y guion bajo (_), sin espacios. No puede ser igual al de otra persona; «Ana» y «ana» cuentan como el mismo usuario. <b>Ejemplo:</b> ana.rojas</>}
              error={fieldErrors.username}
            >
              {input('username')}
              <Rules
                entries={[
                  [
                    'De 4 a 20 caracteres',
                    form.username.length >= 4 && form.username.length <= 20,
                  ],
                  [
                    'Solo letras sin tilde, números, punto y guion bajo',
                    /^[A-Za-z0-9._]+$/.test(form.username),
                  ],
                  [
                    'Sin espacios',
                    !!form.username && !/\s/.test(form.username),
                  ],
                  ['Nadie más lo tiene', availability.available === true],
                ]}
              />
            </Field>
            <Field
              name="password"
              title="Contraseña"
              help={<><b>Para qué sirve:</b> proteger su cuenta. <b>Qué acepta:</b> de 8 a 64 caracteres con una mayúscula, una minúscula, un número y un carácter especial. <b>Ejemplo:</b> Investiga2026!</>}
              error={errors.password}
            >
              {password('password')}
              <Rules entries={passwordRules} />
            </Field>
            <Field
              name="confirm_password"
              title="Confirmar contraseña"
              help="Escriba otra vez la misma contraseña, para comprobar que quedó bien."
              error={errors.confirm_password}
            >
              {password('confirm_password')}
            </Field>
            <Field
              name="email"
              title="Correo electrónico (opcional, recomendado)"
              help={<><b>Para qué sirve:</b> recibir los avisos de la plataforma, recuperar su contraseña sin ayuda y recibir el código de la verificación en dos pasos. <b>Qué acepta:</b> un correo que usted revise. Es opcional. <b>Ejemplo:</b> ana.rojas@universidad.edu.co</>}
              error={errors.email}
            >
              {input('email', 'email')}
              <div className="note sky no-email" role="note">
                <Icon filled>mark_email_unread</Icon>
                <span>
                  Si no registra un correo, no le avisaremos cuando un
                  administrador apruebe su cuenta. Tendrá que intentar entrar de
                  vez en cuando para saber si ya puede.
                </span>
              </div>
              <div className="note sky" role="note">
                <Icon>mail</Icon>
                <span>
                  <b>Le recomendamos registrar un correo.</b> Con él le llegan
                  las notificaciones de la plataforma, puede recuperar su
                  contraseña usted mismo y puede recibir el código de la
                  verificación en dos pasos, que protege más su cuenta.
                </span>
              </div>
            </Field>
            <div className="kv">
              <span>Rol</span>
              <b>Investigador</b>
            </div>
            <div>
              <label className="chk">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                />
                <span>
                  Acepto la política de tratamiento de datos personales.{' '}
                  <a
                    href="/registration/W02c_Politica.dc.html"
                    target="_blank"
                    rel="noreferrer"
                  >
                    Leer la política y los compromisos
                  </a>
                </span>
              </label>
              {errors.policy_accepted && (
                <p className="err" role="alert">
                  {errors.policy_accepted}
                </p>
              )}
            </div>
            <div className="actions">
              <button className="btn wbtn" type="submit" disabled={busy}>
                {busy ? 'Registrando…' : 'Registrarme'}
              </button>
              <Link className="btn out wbtn" to="/login">
                Cancelar
              </Link>
            </div>
          </form>
        </div>
      </main>
    </div>
  )
}

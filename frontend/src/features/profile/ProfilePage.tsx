/**
 * HU_NTP_05 · W-15 y W-15a Mi perfil, solo la parte de seguridad que se entrega
 * ahora: celular comprobado por SMS (A3) y verificación en dos pasos (A5).
 * Los datos personales se muestran, pero su edición es de otra entrega.
 */
import { FormEvent, useEffect, useState } from 'react'
import axios from 'axios'
import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { Icon, Tip } from '../auth/LoginPage'
import { ROLE_TEXT } from '../shell/Shell'
import { securityApi, type Seguridad } from './securityApi'
import '../dataset/dataset.css'
import './profile.css'

export const PROFILE_MSG = {
  ok: 'La información del perfil fue actualizada correctamente.',
  failed: 'No fue posible actualizar la información del perfil. Intente nuevamente.',
  // No lo define el backlog (anotado en el informe).
  phoneMissing: 'Escriba un celular de 10 dígitos, por ejemplo 300 123 4567.',
  codeMissing: 'Escriba los 6 números del mensaje de texto.',
}

function messageOf(error: unknown) {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as { message?: string } | undefined
    if (data?.message) return data.message
  }
  return PROFILE_MSG.failed
}

export default function ProfilePage() {
  const { user } = useAuth()
  const location = useLocation()
  const [estado, setEstado] = useState<Seguridad | null>(null)
  const [celular, setCelular] = useState('')
  const [codigo, setCodigo] = useState('')
  const [enviado, setEnviado] = useState('')
  const [espera, setEspera] = useState(0)
  const [ok, setOk] = useState((location.state as { message?: string } | null)?.message ?? '')
  const [error, setError] = useState('')
  const [campoError, setCampoError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    securityApi.estado().then(setEstado).catch((e) => setError(messageOf(e)))
  }, [])

  useEffect(() => {
    if (espera <= 0) return
    const timer = window.setTimeout(() => setEspera((s) => s - 1), 1000)
    return () => window.clearTimeout(timer)
  }, [espera])

  if (!user) return null
  const esAdmin = user.role === 'ADMIN'

  async function enviarCodigo() {
    setError('')
    setOk('')
    setCampoError('')
    if (celular.replace(/\D/g, '').length < 10) {
      setCampoError(PROFILE_MSG.phoneMissing)
      return
    }
    try {
      const result = await securityApi.enviarCodigo(celular)
      setEnviado(result.message)
      setEspera(result.reenviar_en)
    } catch (e) {
      setCampoError(messageOf(e))
    }
  }

  async function guardarCelular(e: FormEvent) {
    e.preventDefault()
    setError('')
    setOk('')
    setCampoError('')
    if (!/^\d{6}$/.test(codigo.trim())) {
      setCampoError(PROFILE_MSG.codeMissing)
      return
    }
    setBusy(true)
    try {
      const result = await securityApi.verificarCelular(celular, codigo.trim())
      setEstado(result)
      setOk(result.message ?? PROFILE_MSG.ok)
      setCelular('')
      setCodigo('')
      setEnviado('')
    } catch (err) {
      setCampoError(messageOf(err))
    } finally {
      setBusy(false)
    }
  }

  async function cambiarDosPasos() {
    if (!estado || estado.siempre_activa || busy) return
    setBusy(true)
    setError('')
    setOk('')
    try {
      const result = await securityApi.dosPasos(!estado.dos_pasos)
      setEstado(result)
      setOk(result.message ?? PROFILE_MSG.ok)
    } catch (err) {
      setError(messageOf(err))
    } finally {
      setBusy(false)
    }
  }

  const iniciales = user.full_name
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? '')
    .join('')

  return (
    <div className="col" style={{ gap: 24, maxWidth: 860 }}>
      <div className="col" style={{ gap: 6 }}>
        <h1 className="h" style={{ fontSize: 32 }}>
          Mi perfil
        </h1>
        <p className="lead">Aquí ve sus datos y protege su cuenta con un código al iniciar sesión.</p>
      </div>
      {ok && (
        <div className="note ok" role="status">
          <Icon>check_circle</Icon>
          <span>{ok}</span>
        </div>
      )}
      {error && (
        <div className="note red" role="alert">
          <Icon>error</Icon>
          <span>{error}</span>
        </div>
      )}
      <div className="card col" style={{ gap: 18, padding: 24 }}>
        <span aria-hidden="true" style={{ width: 80, height: 80, borderRadius: 40, background: '#D3EEDC', color: '#07472A',
          display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 28, fontWeight: 800 }}>
          {iniciales}
        </span>
        <div className="kv">
          <div><span>Rol</span><span>{ROLE_TEXT[user.role]}</span></div>
          <div><span>Nombre completo</span><span>{user.full_name}</span></div>
          {user.username && <div><span>Nombre de usuario</span><span>{user.username}</span></div>}
        </div>
        <form className="col" style={{ gap: 16 }} onSubmit={guardarCelular} noValidate>
          <div className="wform">
            <div className="fld">
              <div className="lt">
                <label htmlFor="w15t">Celular (opcional)</label>
                <Tip label="Celular">Opcional. Sirve para recibir el código de verificación por mensaje de texto.</Tip>
              </div>
              <input id="w15t" className={`inp num ${campoError && !enviado ? 'bad' : ''}`} type="tel" inputMode="tel"
                autoComplete="tel-national" placeholder={estado?.celular ? `Terminado en ${estado.celular}` : '300 123 4567'}
                value={celular} maxLength={16} onChange={(e) => setCelular(e.target.value)} />
              <p className="help">Antes de guardarlo le enviaremos un código por SMS para comprobar que es suyo.</p>
            </div>
            <div className="fld">
              <div className="lt">
                <label htmlFor="w15k">Código que le llegó por SMS</label>
                <Tip label="Código que le llegó por SMS">
                  Los 6 dígitos del mensaje de texto que le enviamos para comprobar el celular.
                </Tip>
              </div>
              <input id="w15k" className={`inp num ${campoError && enviado ? 'bad' : ''}`} inputMode="numeric"
                autoComplete="one-time-code" placeholder="6 dígitos" maxLength={6} value={codigo}
                onChange={(e) => setCodigo(e.target.value.replace(/\D/g, ''))} />
              <button type="button" className="link-btn" onClick={enviarCodigo} disabled={espera > 0}>
                {espera > 0 ? `Enviar código por SMS (${espera} s)` : 'Enviar código por SMS'}
              </button>
            </div>
          </div>
          {enviado && (
            <p className="sm" role="status">
              {enviado}
            </p>
          )}
          {campoError && (
            <p className="err" role="alert">
              <Icon>error</Icon>
              {campoError}
            </p>
          )}
          <div className="row2" style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
            <button type="submit" className="btn wbtn" disabled={busy}>
              Guardar cambios
            </button>
            <button type="button" className="btn out wbtn" onClick={() => {
              setCelular('')
              setCodigo('')
              setEnviado('')
              setCampoError('')
            }}>
              Cancelar
            </button>
          </div>
        </form>
      </div>
      <div className="card col" style={{ gap: 12, padding: 24 }}>
        <h2 className="h2">Verificación en dos pasos</h2>
        <div className="row2" style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
          <p className="grow" style={{ fontSize: 18, lineHeight: 1.35, margin: 0, flex: 1 }} id="dos-pasos">
            Pedir un código cada vez que inicie sesión
          </p>
          {estado?.siempre_activa ? (
            <span className="lockt">
              <Icon>lock</Icon>
              Siempre activa
            </span>
          ) : (
            <button type="button" role="switch" aria-checked={!!estado?.dos_pasos} aria-labelledby="dos-pasos"
              className={`sw ${estado?.dos_pasos ? 'on' : ''}`} disabled={!estado || busy} onClick={cambiarDosPasos} />
          )}
        </div>
        <p className="sm">
          {esAdmin
            ? 'Para los administradores no se puede deshabilitar desde aquí: es obligatoria mientras la opción esté habilitada en Seguridad de la plataforma. El código le llega al correo, por SMS o lo muestra una app de códigos, como usted elija al iniciar sesión.'
            : 'Protege su cuenta si alguien conoce su contraseña. El código le llega al correo, por SMS o lo muestra una app de códigos, como usted elija. Para los administradores siempre está activa.'}
        </p>
        {estado && (
          <div className="list" style={{ marginTop: 4 }}>
            <div className="it">
              <span className="lead-ic"><Icon>mail</Icon></span>
              <span className="grow">
                <span className="t" style={{ display: 'block' }}>Correo</span>
                <span className="s">{estado.correo ? 'Configurado' : 'Sin correo registrado'}</span>
              </span>
              {estado.correo && <span className="tag ok"><Icon>check_circle</Icon>Listo</span>}
            </div>
            <div className="it">
              <span className="lead-ic"><Icon>sms</Icon></span>
              <span className="grow">
                <span className="t" style={{ display: 'block' }}>Mensaje de texto (SMS)</span>
                <span className="s">
                  {estado.celular ? `Celular terminado en ${estado.celular}` : 'Sin celular comprobado'}
                </span>
              </span>
              {estado.celular && <span className="tag ok"><Icon>check_circle</Icon>Listo</span>}
            </div>
            <Link className="it" to="/perfil/app-codigos">
              <span className="lead-ic"><Icon>phonelink_lock</Icon></span>
              <span className="grow">
                <span className="t" style={{ display: 'block' }}>App de códigos</span>
                <span className="s">
                  {estado.app_codigos ? 'Configurada' : 'Sirve sin correo ni celular. Clic para configurarla.'}
                </span>
              </span>
              {estado.app_codigos ? <span className="tag ok"><Icon>check_circle</Icon>Listo</span> : <Icon>chevron_right</Icon>}
            </Link>
          </div>
        )}
      </div>
    </div>
  )
}

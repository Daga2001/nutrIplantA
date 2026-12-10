/** HU_NTP_05 A5 · W-15c Configurar la app de códigos. */
import { FormEvent, useEffect, useRef, useState } from 'react'
import axios from 'axios'
import { Link, useNavigate } from 'react-router-dom'
import { Icon, Tip } from '../auth/LoginPage'
import { securityApi, type AppCodigos } from './securityApi'
import { PROFILE_MSG } from './ProfilePage'
import '../dataset/dataset.css'
import './profile.css'

function messageOf(error: unknown) {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as { message?: string } | undefined
    if (data?.message) return data.message
  }
  return PROFILE_MSG.failed
}

export default function AppCodigosPage() {
  const navigate = useNavigate()
  const [setup, setSetup] = useState<AppCodigos | null>(null)
  const [codigo, setCodigo] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  // Se pide la clave una sola vez, aunque React monte la pantalla dos veces en desarrollo.
  const pedida = useRef(false)
  useEffect(() => {
    if (pedida.current) return
    pedida.current = true
    securityApi.iniciarApp().then(setSetup).catch((e) => setError(messageOf(e)))
  }, [])

  async function activar(e: FormEvent) {
    e.preventDefault()
    setError('')
    if (!/^\d{6}$/.test(codigo)) {
      setError('Escriba los 6 números que muestra la app.')
      return
    }
    setBusy(true)
    try {
      const result = await securityApi.activarApp(codigo)
      navigate('/perfil', { state: { message: result.message ?? PROFILE_MSG.ok } })
    } catch (err) {
      setError(messageOf(err))
      setBusy(false)
    }
  }

  return (
    <form className="col" style={{ gap: 20, maxWidth: 860 }} onSubmit={activar} noValidate>
      <Link className="back-w" to="/perfil">
        <Icon>arrow_back</Icon>
        Mi perfil
      </Link>
      <div className="col" style={{ gap: 6 }}>
        <h1 className="h" style={{ fontSize: 32 }}>
          Configurar la app de códigos
        </h1>
        <p className="lead">
          Una app de códigos muestra un número nuevo cada 30 segundos en su celular. Sirve para la verificación en dos
          pasos aunque no tenga correo ni señal. Es gratis.
        </p>
      </div>
      {error && (
        <div className="note red" role="alert">
          <Icon>error</Icon>
          <span>{error}</span>
        </div>
      )}
      <div className="card" style={{ display: 'flex', gap: 24, flexWrap: 'wrap', padding: 24 }}>
        {setup ? (
          <img className="qr" src={setup.qr} alt="Código QR para agregar NutrI-PlantA a su app de códigos" />
        ) : (
          <div className="qr" aria-hidden="true" />
        )}
        <p style={{ flex: '1 1 320px', fontSize: 18, lineHeight: 1.5, margin: 0 }}>
          Instale <b>Google Authenticator</b> u otra app de códigos en su celular. En la app, toque «Agregar» y luego
          «Escanear código QR». Escanee el código de la izquierda. Si no puede, escriba la clave:{' '}
          <b className="clave" data-testid="clave">{setup?.clave ?? '…'}</b> Escriba abajo los 6 números que muestra la
          app.
        </p>
      </div>
      <div className="fld">
        <div className="lt">
          <label htmlFor="w15cc">Código de la app</label>
          <Tip label="Código de la app">Los 6 números que muestra la app para NutrI-PlantA. Cambian cada 30 segundos.</Tip>
        </div>
        <input id="w15cc" className="inp num code" inputMode="numeric" autoComplete="one-time-code" maxLength={6}
          value={codigo} onChange={(e) => setCodigo(e.target.value.replace(/\D/g, ''))} />
      </div>
      <div className="row2" style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
        <button type="submit" className="btn wbtn" disabled={busy || !setup}>
          Activar la app de códigos
        </button>
        <Link className="btn out wbtn" to="/perfil">
          Cancelar
        </Link>
      </div>
    </form>
  )
}

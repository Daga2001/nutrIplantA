/** Textos de HU_NTP_03: backlog (numerales 2 a 6) y prototipo W-03, W-03b, W-04, M-03c y M-03d. */
export const RECOVERY = {
  identifierMissing: 'Debe ingresar un correo electrónico.',
  emailFormat: 'El correo electrónico no tiene un formato válido.',
  passwordRules: 'La contraseña no cumple los requisitos mínimos de seguridad.',
  mismatch: 'Las contraseñas no coinciden.',
  linkInvalid: 'El enlace de recuperación no es válido o ya expiró. Solicite uno nuevo.',
  sent: 'Si el correo electrónico se encuentra registrado, recibirá un enlace para restablecer su contraseña.',
  done: 'Su contraseña fue restablecida. Ya puede iniciar sesión.',
  failed: 'No fue posible procesar la solicitud de recuperación. Intente nuevamente.',
}

export function passwordRules(password: string): [string, boolean][] {
  const length = [...password].length
  return [
    ['Entre 8 y 64 caracteres', length >= 8 && length <= 64],
    ['Una mayúscula y una minúscula', /[A-Z]/.test(password) && /[a-z]/.test(password)],
    ['Un número', /[0-9]/.test(password)],
    ['Un carácter especial, como ! o #', /[^\p{L}\p{N}\s]/u.test(password) || password.includes('_')],
  ]
}

export function errorOf(error: unknown): { status?: number; message?: string; fields?: Record<string, string> } {
  const response = (error as { response?: { status?: number; data?: { message?: string; fields?: Record<string, string> } } })
    ?.response
  return { status: response?.status, message: response?.data?.message, fields: response?.data?.fields }
}

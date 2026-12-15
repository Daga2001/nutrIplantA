#!/usr/bin/env bash
# Enciende auth-service, diagnostico-service (con el buzón de desarrollo para los
# códigos) y el gateway en esta máquina, para las pruebas robot de la web y la app.
# Deja los registros en $LOGS (por defecto, $RUNNER_TEMP o /tmp).
#
# Necesita las variables POSTGRES_* y que las migraciones ya se hayan aplicado.
set -euo pipefail
LOGS="${LOGS:-${RUNNER_TEMP:-/tmp}}"
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"
export JWT_SECRET_KEY="${JWT_SECRET_KEY:-$(openssl rand -hex 32)}"
export INTERNAL_API_TOKEN="${INTERNAL_API_TOKEN:-$(openssl rand -hex 32)}"
export TOTP_ENCRYPTION_KEY="${TOTP_ENCRYPTION_KEY:-$(python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')}"
if [ -n "${GITHUB_ENV:-}" ]; then
  # Los pasos siguientes (crear cuentas, leer el buzón) necesitan las mismas claves.
  { echo "JWT_SECRET_KEY=$JWT_SECRET_KEY"; echo "INTERNAL_API_TOKEN=$INTERNAL_API_TOKEN"; } >> "$GITHUB_ENV"
fi

(cd "$RAIZ/services/auth-service" && DIAGNOSTICO_INTERNAL_URL=http://127.0.0.1:8002 \
  nohup uvicorn auth.main:app --host 127.0.0.1 --port 8001 > "$LOGS/auth-service.log" 2>&1 &)
# Banco de imágenes: Garage si scripts/dev/encender_garage.sh dejó su llave; si no, una carpeta.
if [ -n "${GARAGE_ACCESS_KEY_ID:-}" ]; then export STORAGE_BACKEND="${STORAGE_BACKEND:-garage}"; fi
export STORAGE_BACKEND="${STORAGE_BACKEND:-local}" LOCAL_STORAGE_DIR="${LOCAL_STORAGE_DIR:-$LOGS/dataset}"
(cd "$RAIZ/services/diagnostico-service" && APP_ENV=test NOTIFICATION_PROVIDER=outbox \
  nohup uvicorn diagnostico.main:app --host 127.0.0.1 --port 8002 > "$LOGS/diagnostico-service.log" 2>&1 &)
(cd "$RAIZ/gateway" && AUTH_SERVICE_URL=http://127.0.0.1:8001 DIAGNOSTICO_SERVICE_URL=http://127.0.0.1:8002 \
  REGISTRATION_RATE_LIMIT=200 USERNAME_AVAILABILITY_RATE_LIMIT=500 LOGIN_RATE_LIMIT=300 REFRESH_RATE_LIMIT=300 \
  PYTHONPATH=. nohup uvicorn app.main:app --host 127.0.0.1 --port 18000 --no-proxy-headers > "$LOGS/gateway.log" 2>&1 &)

for intento in $(seq 1 30); do
  if curl -sf 'http://127.0.0.1:18000/api/v1/auth/usernames/availability?username=prueba' >/dev/null \
     && curl -sf 'http://127.0.0.1:8002/api/v1/diagnostico/health' >/dev/null; then
    echo 'Servidor listo.'
    exit 0
  fi
  sleep 2
done
echo 'El servidor no respondió a tiempo.'
cat "$LOGS/auth-service.log" "$LOGS/diagnostico-service.log" "$LOGS/gateway.log"
exit 1

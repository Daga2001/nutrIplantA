#!/usr/bin/env bash
# Crea las cuentas que usan las pruebas robot (web y app) y escribe sus datos
# como variables de entorno en el archivo indicado (por defecto, $GITHUB_ENV).
#
# Necesita las variables POSTGRES_* y JWT_SECRET_KEY del auth-service, y que
# las migraciones ya se hayan aplicado.
set -euo pipefail
DESTINO="${1:-${GITHUB_ENV:-/dev/stdout}}"
SELLO="$(date +%s)"
export NEW_USER_PASSWORD="${E2E_PASSWORD:-Prueba-Robot-2026!}"

crear() { python -m auth.tools.create_user "$@"; }

ADMIN_ID=$(crear --role ADMIN --username "admin.r${SELLO}" --full-name "Diego Pardo" --email "admin.r${SELLO}@robot.test")
crear --role INVESTIGADOR --username "inv.r${SELLO}" --full-name "Ana Rojas Mejía" >/dev/null
crear --role INVESTIGADOR --username "pend.r${SELLO}" --full-name "Ana Pendiente" --status PENDIENTE_APROBACION >/dev/null
crear --role AGRICULTOR --username "agri.r${SELLO}" --full-name "Carlos Ramírez" >/dev/null
# HU_NTP_42: dos investigadores esperando aprobación (uno con correo y otro sin correo).
crear --role INVESTIGADOR --username "porap.r${SELLO}" --full-name "María Fernanda Ruiz" --email "porap.r${SELLO}@robot.test" --status PENDIENTE_APROBACION >/dev/null
crear --role INVESTIGADOR --username "porrc.r${SELLO}" --full-name "Óscar Lemos" --status PENDIENTE_APROBACION >/dev/null
SUP_ID=$(crear --role SUPERVISOR --username "sup.r${SELLO}" --full-name "Laura Méndez" --email "sup.r${SELLO}@robot.test" --two-factor)

{
  echo "E2E_PASSWORD=${NEW_USER_PASSWORD}"
  echo "E2E_ADMIN_USER=admin.r${SELLO}"
  echo "E2E_ADMIN_ID=${ADMIN_ID}"
  echo "E2E_INV_USER=inv.r${SELLO}"
  echo "E2E_PENDING_USER=pend.r${SELLO}"
  echo "E2E_FARMER_USER=agri.r${SELLO}"
  echo "E2E_TO_APPROVE_USER=porap.r${SELLO}"
  echo "E2E_TO_REJECT_USER=porrc.r${SELLO}"
  echo "E2E_SUPERVISOR_USER=sup.r${SELLO}"
  echo "E2E_SUPERVISOR_ID=${SUP_ID}"
} >> "$DESTINO"

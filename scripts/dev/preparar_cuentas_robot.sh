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
# HU_NTP_05: una investigadora propia para el robot de Mi perfil (activa su segundo paso).
PERF_ID=$(crear --role INVESTIGADOR --username "perf.r${SELLO}" --full-name "Sofía Cardona")
# HU_NTP_03: un investigador con correo para el robot de recuperar la contraseña.
RECU_ID=$(crear --role INVESTIGADOR --username "recu.r${SELLO}" --full-name "Andrés Ospina" --email "recu.r${SELLO}@robot.test")
SUP_ID=$(crear --role SUPERVISOR --username "sup.r${SELLO}" --full-name "Laura Méndez" --email "sup.r${SELLO}@robot.test" --two-factor)

# HU_NTP_32 (A5): una finca con un cultivo para cargar fotos al banco de imágenes.
FINCA_DATASET="Finca Robot Dataset ${SELLO}"
PGPASSWORD="${POSTGRES_PASSWORD:-}" psql -q -v ON_ERROR_STOP=1 -h "${POSTGRES_HOST:-127.0.0.1}" -p "${POSTGRES_PORT:-5432}" \
  -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-nutriplanta_test}" -v finca="$FINCA_DATASET" -v sup="$SUP_ID" <<'SQL'
WITH f AS (
  INSERT INTO diagnostico.fincas (id, nombre, ubicacion, descripcion, created_by, created_at, updated_at)
  VALUES (gen_random_uuid(), :'finca', 'Vereda El Lucero, Roldanillo', NULL, :'sup', now(), now()) RETURNING id
), m AS (
  INSERT INTO diagnostico.finca_miembros (finca_id, user_id, rol, created_at)
  SELECT id, :'sup', 'SUPERVISOR', now() FROM f
)
INSERT INTO diagnostico.cultivos (id, finca_id, lote, nombre_cultivo_id, variedad_id, suelo_id, etapa_id,
                                  edad_meses, created_by, created_at, updated_at)
SELECT gen_random_uuid(), f.id, '3',
       (SELECT id FROM diagnostico.catalogo WHERE tipo = 'CULTIVO' AND nombre = 'Uva Isabella'),
       (SELECT id FROM diagnostico.catalogo WHERE tipo = 'VARIEDAD' AND nombre = 'Isabella'),
       (SELECT id FROM diagnostico.catalogo WHERE tipo = 'SUELO' AND nombre = 'Franco'),
       (SELECT id FROM diagnostico.catalogo WHERE tipo = 'ETAPA' AND nombre = 'Floración'),
       36, :'sup', now(), now()
FROM f;
SQL

{
  echo "E2E_PASSWORD=${NEW_USER_PASSWORD}"
  echo "E2E_DATASET_FINCA=${FINCA_DATASET}"
  echo "E2E_ADMIN_USER=admin.r${SELLO}"
  echo "E2E_ADMIN_ID=${ADMIN_ID}"
  echo "E2E_INV_USER=inv.r${SELLO}"
  echo "E2E_PENDING_USER=pend.r${SELLO}"
  echo "E2E_FARMER_USER=agri.r${SELLO}"
  echo "E2E_TO_APPROVE_USER=porap.r${SELLO}"
  echo "E2E_TO_REJECT_USER=porrc.r${SELLO}"
  echo "E2E_SUPERVISOR_USER=sup.r${SELLO}"
  echo "E2E_SUPERVISOR_ID=${SUP_ID}"
  echo "E2E_PROFILE_USER=perf.r${SELLO}"
  echo "E2E_PROFILE_ID=${PERF_ID}"
  echo "E2E_RECOVERY_USER=recu.r${SELLO}"
  echo "E2E_RECOVERY_ID=${RECU_ID}"
} >> "$DESTINO"

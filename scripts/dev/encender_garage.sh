#!/usr/bin/env bash
# Enciende Garage (ADR-07) en un contenedor para las pruebas de CI y deja sus
# datos de conexión como variables de entorno (en $GITHUB_ENV si existe).
# Usa la misma configuración de infra/garage/garage.toml que docker-compose.
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"
DESTINO="${GITHUB_ENV:-/dev/stdout}"
LLAVE="GK$(openssl rand -hex 12)"
SECRETO="$(openssl rand -hex 32)"
BUCKET="${GARAGE_DATASET_BUCKET:-dataset}"

docker run -d --name garage -p 127.0.0.1:3900:3900 \
  -v "$RAIZ/infra/garage/garage.toml:/etc/garage.toml:ro" \
  -e GARAGE_RPC_SECRET="$(openssl rand -hex 32)" \
  -e GARAGE_ADMIN_TOKEN="$(openssl rand -base64 32)" \
  -e GARAGE_DEFAULT_ACCESS_KEY="$LLAVE" \
  -e GARAGE_DEFAULT_SECRET_KEY="$SECRETO" \
  -e GARAGE_DEFAULT_BUCKET="$BUCKET" \
  dxflrs/garage:v2.6.0 /garage server --single-node --default-bucket >/dev/null

for intento in $(seq 1 30); do
  if GARAGE_KEY="$LLAVE" GARAGE_SECRET="$SECRETO" BUCKET="$BUCKET" python - <<'PY' 2>/dev/null
import os
import boto3
from botocore.config import Config
s3 = boto3.client("s3", endpoint_url="http://127.0.0.1:3900", region_name="garage",
                  aws_access_key_id=os.environ["GARAGE_KEY"], aws_secret_access_key=os.environ["GARAGE_SECRET"],
                  config=Config(s3={"addressing_style": "path"}))
s3.head_bucket(Bucket=os.environ["BUCKET"])
PY
  then
    {
      echo "GARAGE_ENDPOINT=http://127.0.0.1:3900"
      echo "GARAGE_ACCESS_KEY_ID=$LLAVE"
      echo "GARAGE_SECRET_ACCESS_KEY=$SECRETO"
      echo "GARAGE_DATASET_BUCKET=$BUCKET"
      echo "GARAGE_TEST_ENDPOINT=http://127.0.0.1:3900"
      echo "GARAGE_TEST_ACCESS_KEY=$LLAVE"
      echo "GARAGE_TEST_SECRET_KEY=$SECRETO"
      echo "GARAGE_TEST_BUCKET=$BUCKET"
    } >> "$DESTINO"
    echo 'Garage listo.'
    exit 0
  fi
  sleep 2
done
echo 'Garage no respondió a tiempo.'
docker logs garage || true
exit 1

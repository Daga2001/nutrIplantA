#!/usr/bin/env bash
# Corre las pruebas robot de la app (registro, iniciar y cerrar sesión) en un celular o emulador Android conectado.
#
# Antes de llamarlo:
#   - el servidor de desarrollo debe estar encendido en el puerto 18000 del
#     computador (el emulador lo ve como http://10.0.2.2:18000);
#   - la app de prueba ya debe estar compilada con:
#       flutter build apk --debug --target=integration_test/app_test.dart \
#         --dart-define-from-file=config/development.example.json
#
# Deja como evidencia:
#   build/capturas/*.png  capturas de pantalla que toma la prueba
#   build/video/*.mp4     grabación de la pantalla del celular mientras corre
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p build/capturas build/video

adb wait-for-device
DISPOSITIVO="$(adb devices | awk 'NR > 1 && $2 == "device" { print $1; exit }')"
echo "Celular o emulador: ${DISPOSITIVO}"

# En emuladores lentos el lanzador de Android a veces muestra «no responde».
# No afecta la prueba, pero tapa el video: se ocultan esos avisos.
adb -s "$DISPOSITIVO" shell settings put global hide_error_dialogs 1 || true
adb -s "$DISPOSITIVO" shell am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS > /dev/null || true

# Graba la pantalla en tramos de 3 minutos (el máximo de screenrecord).
(
  tramo=0
  while true; do
    adb -s "$DISPOSITIVO" shell screenrecord --time-limit 180 "/data/local/tmp/robot_${tramo}.mp4" || sleep 2
    tramo=$((tramo + 1))
  done
) &
GRABADOR=$!

set +e
# Límite de 20 minutos para que una prueba trabada no deje el flujo colgado.
timeout 1200 flutter drive \
  --driver=test_driver/integration_test.dart \
  --target=integration_test/app_test.dart \
  --use-application-binary=build/app/outputs/flutter-apk/app-debug.apk \
  -d "$DISPOSITIVO"
RESULTADO=$?
set -e

# Detiene la grabación para que el último video quede bien cerrado.
kill "$GRABADOR" 2>/dev/null || true
adb -s "$DISPOSITIVO" shell pkill -INT screenrecord || true
sleep 3
for video in $(adb -s "$DISPOSITIVO" shell 'ls /data/local/tmp/robot_*.mp4' 2>/dev/null | tr -d '\r'); do
  adb -s "$DISPOSITIVO" pull "$video" build/video/ || true
done

exit "$RESULTADO"

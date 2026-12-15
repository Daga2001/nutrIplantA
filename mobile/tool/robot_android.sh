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
# Evidencias (opcional): compile con --dart-define=E2E_PAUSA_MS=1500 y corra con
# EVIDENCIA=1. Además graba la pantalla del celular y, si hay ffmpeg, deja:
#   build/video/HU_NTP_NN.mp4    un video por historia
#   build/video/capturas/*.png   las capturas, sacadas de la grabación
# La carpeta build/ está en .gitignore: las evidencias nunca van al repositorio.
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

GRABADOR=""
if [ -n "${EVIDENCIA:-}" ]; then
  rm -f build/video/* && adb -s "$DISPOSITIVO" shell 'rm -f /data/local/tmp/robot_*.mp4'
  # Los celulares nuevos graban sin límite (--time-limit 0); los demás, tramos de
  # 3 minutos. De cada tramo se anota la hora en que empezó, según el celular.
  (
    tramo=0
    limite=0
    while true; do
      inicio="$(adb -s "$DISPOSITIVO" shell 'echo $EPOCHREALTIME' | tr -d '\r')"
      echo "robot_${tramo}.mp4 ${inicio}" >> build/video/tramos.txt
      if ! adb -s "$DISPOSITIVO" shell screenrecord --bit-rate 6000000 --time-limit "$limite" "/data/local/tmp/robot_${tramo}.mp4"; then
        limite=180
        sleep 1
      fi
      tramo=$((tramo + 1))
    done
  ) &
  GRABADOR=$!
fi

set +e
# Límite de 20 minutos para que una prueba trabada no deje el flujo colgado.
timeout 1200 flutter drive \
  --driver=test_driver/integration_test.dart \
  --target=integration_test/app_test.dart \
  --use-application-binary=build/app/outputs/flutter-apk/app-debug.apk \
  -d "$DISPOSITIVO" | tee build/robot.log
RESULTADO=${PIPESTATUS[0]}
set -e

if [ -n "$GRABADOR" ]; then
  # Detiene la grabación con calma para que el video quede bien cerrado.
  kill "$GRABADOR" 2>/dev/null || true
  adb -s "$DISPOSITIVO" shell pkill -INT screenrecord || true
  sleep 5
  for video in $(adb -s "$DISPOSITIVO" shell 'ls /data/local/tmp/robot_*.mp4' 2>/dev/null | tr -d '\r'); do
    adb -s "$DISPOSITIVO" pull "$video" build/video/ || true
  done
  cp build/robot.log build/video/robot.log
  if command -v ffmpeg > /dev/null; then
    python3 tool/cortar_videos.py build/video || echo 'Aviso: no se pudieron separar los videos por historia.'
  fi
fi

exit "$RESULTADO"

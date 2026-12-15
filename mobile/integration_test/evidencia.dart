// Ayudas para grabar un video por historia de usuario con las pruebas robot.
//
// Cada prueba avisa qué historia empieza y el aviso queda en el registro de
// `flutter drive` con su hora. Después, tool/cortar_videos.py usa esos avisos
// para partir la grabación del celular en un video por historia.
//
// Las capturas y los videos nunca se guardan en el repositorio.
import 'package:flutter/foundation.dart';
import 'package:flutter_test/flutter_test.dart';

/// Mayor que 0 cuando se está grabando: cuánto se queda quieta la pantalla en
/// cada captura, para que el video se alcance a leer. Normalmente es 0.
const pausaMs = int.fromEnvironment('E2E_PAUSA_MS');
const grabando = pausaMs > 0;

/// Avisa que desde este momento se muestra [codigo] (por ejemplo, HU_NTP_07).
/// Con «FIN» lo que sigue no pertenece a ninguna historia.
void historia(String codigo) =>
    debugPrint('EVIDENCIA ${DateTime.now().millisecondsSinceEpoch} $codigo');

/// Al grabar, la captura se saca después del video. Tomarla con Flutter congela
/// la pantalla del celular, y en el video no se vería lo que el robot escribe.
Future<void> capturaDelVideo(WidgetTester tester, String nombre) async {
  // Que terminen las animaciones antes de la pausa.
  await tester.pump(const Duration(milliseconds: 500));
  debugPrint('CAPTURA ${DateTime.now().millisecondsSinceEpoch} $nombre');
  await tester.pump(const Duration(milliseconds: pausaMs));
}

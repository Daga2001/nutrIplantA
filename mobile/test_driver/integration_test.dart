// Lado del computador de la prueba robot: guarda en build/capturas las
// capturas de pantalla que toma integration_test/registro_test.dart.
import 'dart:io';

import 'package:integration_test/integration_test_driver_extended.dart';

Future<void> main() => integrationDriver(
  onScreenshot:
      (String nombre, List<int> imagen, [Map<String, Object?>? args]) async {
        final archivo = await File('build/capturas/$nombre.png')
            .create(recursive: true);
        await archivo.writeAsBytes(imagen);
        return true;
      },
);

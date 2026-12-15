// Prueba robot de recuperar la contraseña en la app (HU_NTP_03 · SCRUM-21 y 23),
// contra el servidor real. La página para crear la contraseña nueva se abre en el
// navegador (M-03c) y la prueba la prueba robot de la web.
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/fincas/data/fincas_cache.dart';
import 'package:nutriplanta/features/session/data/session_storage.dart';
import 'package:nutriplanta/main.dart';
import 'evidencia.dart';
import 'sesion_test.dart'
    show agricultor, buzon, captura, escribirTexto, esperar, listaLogin, supervisor, supervisorId, tocarEn, tokenInterno;
import 'sesion_test.dart' as sesion show binding;

const enviado = 'Si el correo electrónico se encuentra registrado, recibirá un enlace para restablecer su contraseña.';

Finder get listaRecuperar =>
    find.descendant(of: find.byKey(const Key('recuperar-list')), matching: find.byType(Scrollable)).first;

Future<int> enlacesEnElBuzon(String destinatario) async {
  final respuesta = await http.get(
    Uri.parse('$buzon/internal/v1/dev/outbox').replace(queryParameters: {'recipient_id': destinatario}),
    headers: {'X-Internal-Token': tokenInterno},
  );
  expect(respuesta.statusCode, 200);
  final mensajes = jsonDecode(respuesta.body) as List<dynamic>;
  return mensajes.where((m) => (m as Map<String, dynamic>)['purpose'] == 'password_reset').length;
}

Future<void> pedirEnlace(WidgetTester tester, String usuario) async {
  final campo = find.descendant(
    of: find.byKey(const Key('recuperar-identificador')),
    matching: find.byType(TextField),
  );
  await escribirTexto(tester, campo, usuario);
  await tocarEn(tester, listaRecuperar, find.byKey(const Key('recuperar-enviar')));
}

void main() {
  sesion.binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  group('Recuperar la contraseña en la app (HU_NTP_03)', () {
    setUp(() => historia('HU_NTP_03'));
    tearDown(() => historia('FIN'));

    testWidgets('12. Pide el enlace desde Iniciar sesión; la respuesta es la misma con o sin correo', (tester) async {
      await tester.pumpWidget(
        NutriplantaApp(key: UniqueKey(), storage: MemorySessionStorage(), fincasCache: MemoryFincasCache()),
      );
      await esperar(tester, find.byKey(const Key('login-list')));
      await tocarEn(tester, listaLogin, find.text('¿Olvidó su contraseña?'));
      await esperar(tester, find.text('Recuperar el acceso'));
      await captura(tester, '40_recuperar');

      await tocarEn(tester, listaRecuperar, find.byKey(const Key('recuperar-enviar')));
      await esperar(tester, find.text('Debe ingresar un correo electrónico.'));

      // El agricultor del robot no tiene correo: mismo mensaje, sin enlace.
      await pedirEnlace(tester, agricultor);
      await esperar(tester, find.text('Revise su correo'));
      expect(find.text(enviado), findsOneWidget);
      await captura(tester, '41_enlace_enviado');
      await tester.tap(find.byKey(const Key('enviado-volver')));
      await esperar(tester, find.byKey(const Key('login-list')));
      // Espera a que terminen de salir las pantallas anteriores antes de abrir otra.
      final fin = DateTime.now().add(const Duration(seconds: 10));
      while (find.text('Recuperar el acceso').evaluate().isNotEmpty && DateTime.now().isBefore(fin)) {
        await tester.pump(const Duration(milliseconds: 200));
      }
      await tester.pump(const Duration(milliseconds: 500));

      // La supervisora sí tiene correo: el enlace llega al buzón.
      final antes = await enlacesEnElBuzon(supervisorId);
      await tocarEn(tester, listaLogin, find.text('¿Olvidó su contraseña?'));
      await esperar(tester, find.text('Recuperar el acceso'));
      await pedirEnlace(tester, supervisor);
      await esperar(tester, find.text('Revise su correo'));
      final limite = DateTime.now().add(const Duration(seconds: 15));
      while (await enlacesEnElBuzon(supervisorId) == antes && DateTime.now().isBefore(limite)) {
        await tester.pump(const Duration(milliseconds: 300));
      }
      expect(await enlacesEnElBuzon(supervisorId), antes + 1);
    });
  });
}

// Prueba robot de iniciar sesión (HU_NTP_02 · SCRUM-8) y cerrar sesión
// (HU_NTP_04 · SCRUM-13) en la app.
//
// Usa el servidor real (gateway, cuentas, notificaciones con el buzón de
// desarrollo y PostgreSQL) y las cuentas que crea
// scripts/dev/preparar_cuentas_robot.sh. Los datos llegan con --dart-define.
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/session/data/session_storage.dart';
import 'package:nutriplanta/main.dart';

import 'evidencia.dart';

const clave = String.fromEnvironment('E2E_PASSWORD');
const agricultor = String.fromEnvironment('E2E_FARMER_USER');
const supervisor = String.fromEnvironment('E2E_SUPERVISOR_USER');
const supervisorId = String.fromEnvironment('E2E_SUPERVISOR_ID');
const investigador = String.fromEnvironment('E2E_INV_USER');
const buzon = String.fromEnvironment(
  'DIAGNOSTICO_INTERNAL_URL',
  defaultValue: 'http://10.0.2.2:8002',
);
const tokenInterno = String.fromEnvironment('INTERNAL_API_TOKEN');

late IntegrationTestWidgetsFlutterBinding binding;
var superficieConvertida = false;

Finder get listaLogin => find
    .descendant(
      of: find.byKey(const Key('login-list')),
      matching: find.byType(Scrollable),
    )
    .first;

Finder get listaSegundoPaso => find
    .descendant(
      of: find.byKey(const Key('second-step-list')),
      matching: find.byType(Scrollable),
    )
    .first;

Future<void> esperar(
  WidgetTester tester,
  Finder buscado, {
  Duration limite = const Duration(seconds: 30),
}) async {
  final fin = DateTime.now().add(limite);
  while (DateTime.now().isBefore(fin)) {
    await tester.pump(const Duration(milliseconds: 200));
    if (buscado.evaluate().isNotEmpty) return;
  }
  throw TestFailure('No apareció en pantalla: $buscado');
}

Future<void> captura(WidgetTester tester, String nombre) async {
  if (defaultTargetPlatform != TargetPlatform.android) return;
  if (grabando) return capturaDelVideo(tester, nombre);
  try {
    if (!superficieConvertida) {
      await binding.convertFlutterSurfaceToImage();
      superficieConvertida = true;
    }
    await tester.pump(const Duration(milliseconds: 300));
    await binding.takeScreenshot(nombre);
  } catch (error) {
    debugPrint('Aviso: no se pudo tomar la captura $nombre: $error');
  }
}

Future<void> cerrarTeclado(WidgetTester tester) async {
  FocusManager.instance.primaryFocus?.unfocus();
  final fin = DateTime.now().add(const Duration(seconds: 5));
  while (DateTime.now().isBefore(fin)) {
    await tester.pump(const Duration(milliseconds: 200));
    if (tester.view.viewInsets.bottom == 0) break;
  }
  await tester.pump(const Duration(milliseconds: 300));
}

/// Baja (o sube) por [lista] hasta [buscado] y lo toca. Si justo antes del
/// toque el teclado movió la pantalla y ya no está, lo vuelve a buscar.
Future<void> tocarEn(WidgetTester tester, Finder lista, Finder buscado) async {
  for (var intento = 1; ; intento++) {
    await cerrarTeclado(tester);
    try {
      await tester.scrollUntilVisible(buscado, 250, scrollable: lista);
      await tester.ensureVisible(buscado);
      await tester.pump(const Duration(milliseconds: 300));
    } on StateError {
      // La lista se reconstruyó mientras bajaba: se intenta de nuevo.
    }
    await esperarQueSeQuede(tester, lista);
    if (buscado.evaluate().isNotEmpty) {
      await tester.tap(buscado);
      await tester.pump();
      return;
    }
    if (intento == 4) {
      throw TestFailure('No se pudo tocar, no está en pantalla: $buscado');
    }
    await tester.pump(const Duration(milliseconds: 500));
  }
}

/// Espera a que la lista deje de moverse. Si el robot toca mientras la lista
/// todavía se desliza, Flutter solo frena la lista y el botón no recibe el toque.
Future<void> esperarQueSeQuede(WidgetTester tester, Finder lista) async {
  final fin = DateTime.now().add(const Duration(seconds: 3));
  double? antes;
  while (DateTime.now().isBefore(fin)) {
    await tester.pump(const Duration(milliseconds: 100));
    if (lista.evaluate().isEmpty) return;
    final posicion = tester.state<ScrollableState>(lista).position;
    if (!posicion.isScrollingNotifier.value && posicion.pixels == antes) return;
    antes = posicion.pixels;
  }
}

/// Sube al principio de la lista, donde aparecen los avisos.
Future<void> subir(WidgetTester tester, Finder lista) async {
  for (var i = 0; i < 6; i++) {
    await tester.drag(lista, const Offset(0, 600));
    await tester.pump(const Duration(milliseconds: 150));
  }
  await tester.pump(const Duration(milliseconds: 300));
}

Future<void> escribirCampo(WidgetTester tester, int indice, String valor) async {
  final campo = find.descendant(
    of: find.byKey(const Key('login-list')),
    matching: find.byType(TextField),
  );
  await tester.scrollUntilVisible(campo.at(indice), 200, scrollable: listaLogin);
  await escribirTexto(tester, campo.at(indice), valor);
}

/// Escribe [valor] y comprueba que quedó completo. A veces el teclado del
/// celular virtual pierde una letra mientras sube; si pasa, lo vuelve a escribir.
Future<void> escribirTexto(WidgetTester tester, Finder campo, String valor) async {
  for (var intento = 1; ; intento++) {
    await tester.enterText(campo, valor);
    await tester.pump();
    await cerrarTeclado(tester);
    final escrito = tester.widget<TextField>(campo).controller?.text;
    if (escrito == null || escrito == valor) return;
    if (intento == 3) {
      throw TestFailure('El campo quedó con ${escrito.length} caracteres en vez de ${valor.length}');
    }
    debugPrint('Aviso: el teclado perdió letras; se escribe otra vez ($intento)');
    await tester.pump(const Duration(milliseconds: 500));
  }
}

Future<void> iniciarSesion(
  WidgetTester tester,
  String usuario,
  String contrasena, {
  bool recordar = false,
}) async {
  await esperar(tester, find.byKey(const Key('login-list')));
  await subir(tester, listaLogin);
  await escribirCampo(tester, 0, usuario);
  await escribirCampo(tester, 1, contrasena);
  if (recordar) {
    await tocarEn(tester, listaLogin, find.text('Recordarme en este celular'));
  }
  await tocarEn(
    tester,
    listaLogin,
    find.widgetWithText(FilledButton, 'Iniciar sesión'),
  );
}

/// Lee el último código que el servidor «envió» a [destinatario]. En pruebas,
/// diagnostico-service lo guarda en el buzón de desarrollo en vez de enviarlo.
Future<String> ultimoCodigo(String destinatario) async {
  final respuesta = await http.get(
    Uri.parse(
      '$buzon/internal/v1/dev/outbox',
    ).replace(queryParameters: {'recipient_id': destinatario}),
    headers: {'X-Internal-Token': tokenInterno},
  );
  expect(respuesta.statusCode, 200);
  final mensajes = jsonDecode(respuesta.body) as List<dynamic>;
  return (mensajes.last as Map<String, dynamic>)['code'] as String;
}

void main() {
  binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  setUp(() => superficieConvertida = false);

  group('Iniciar y cerrar sesión en la app (HU_NTP_02 y HU_NTP_04)', () {
    setUp(() => historia('HU_NTP_02'));
    tearDown(() => historia('FIN'));

    testWidgets(
      '7. Un agricultor entra con «Recordarme», la app recuerda la sesión y la cierra desde el Menú',
      (tester) async {
        // Almacenamiento seguro real del teléfono, empezando limpio.
        final guardado = SecureSessionStorage();
        await guardado.clear();
        await tester.pumpWidget(NutriplantaApp(key: UniqueKey()));
        await esperar(tester, find.text('Usuario o correo'));
        await captura(tester, '09_iniciar_sesion');

        await iniciarSesion(tester, agricultor, clave, recordar: true);
        await esperar(tester, find.text('Inicio de sesión realizado correctamente.'));
        expect(find.textContaining(', Carlos'), findsOneWidget);
        await captura(tester, '10_inicio_agricultor');
        expect(await guardado.readRefreshToken(), isNotNull);

        // Se «cierra» y se vuelve a abrir la app: entra sin pedir la contraseña.
        await tester.pumpWidget(const SizedBox.shrink());
        await tester.pumpWidget(NutriplantaApp(key: UniqueKey()));
        await esperar(tester, find.textContaining(', Carlos'));
        expect(find.text('Usuario o correo'), findsNothing);

        historia('HU_NTP_04');
        await tester.tap(find.text('Menú'));
        await esperar(tester, find.text('Cerrar sesión'));
        expect(find.text('Carlos Ramírez'), findsOneWidget);
        await captura(tester, '11_menu_agricultor');
        await tester.tap(find.text('Cerrar sesión'));
        await esperar(tester, find.text('La sesión ha finalizado correctamente.'));
        await captura(tester, '12_sesion_cerrada');
        expect(await guardado.readRefreshToken(), isNull);
      },
    );

    testWidgets('8. Un investigador en la app recibe la pista de usar la página web', (
      tester,
    ) async {
      await tester.pumpWidget(NutriplantaApp(storage: MemorySessionStorage()));
      await iniciarSesion(tester, investigador, clave);
      await subir(tester, listaLogin);
      await esperar(tester, find.text('Usuario o contraseña incorrectos.'));
      expect(
        find.text('Si usted es investigador o administrador, entre desde la página web.'),
        findsOneWidget,
      );
      await captura(tester, '13_plataforma_equivocada');
    });

    testWidgets('9. Un supervisor con verificación en dos pasos entra con el código del correo', (
      tester,
    ) async {
      await tester.pumpWidget(NutriplantaApp(storage: MemorySessionStorage()));
      await iniciarSesion(tester, supervisor, clave);
      await esperar(tester, find.text('Confirme que es usted'));
      await captura(tester, '14_segundo_paso');
      await tocarEn(tester, listaSegundoPaso, find.text('Enviar código'));
      await esperar(tester, find.textContaining('Le enviamos el código'));
      final codigo = await ultimoCodigo(supervisorId);
      final campo = find.descendant(
        of: find.byKey(const Key('second-step-list')),
        matching: find.byType(TextField),
      );
      await tester.scrollUntilVisible(campo, 200, scrollable: listaSegundoPaso);
      await tester.enterText(campo, codigo);
      await tester.pump();
      await cerrarTeclado(tester);
      await captura(tester, '15_codigo_escrito');
      await tocarEn(
        tester,
        listaSegundoPaso,
        find.widgetWithText(FilledButton, 'Verificar y entrar'),
      );
      await esperar(tester, find.textContaining(', Laura'));
      await captura(tester, '16_inicio_supervisor');
    });

    testWidgets('10. Cinco intentos fallidos bloquean 15 minutos', (tester) async {
      final nadie = 'nadie${DateTime.now().millisecondsSinceEpoch % 10000000000}';
      await tester.pumpWidget(NutriplantaApp(storage: MemorySessionStorage()));
      for (var intento = 1; intento <= 5; intento++) {
        await iniciarSesion(tester, nadie, 'Mala-Clave-1');
        await subir(tester, listaLogin);
        await esperar(
          tester,
          find.text(
            intento < 5
                ? 'Usuario o contraseña incorrectos.'
                : 'Demasiados intentos fallidos. Intente de nuevo en 15 minutos.',
          ),
        );
      }
      await tester.scrollUntilVisible(
        find.text('Crear una contraseña nueva'),
        200,
        scrollable: listaLogin,
      );
      expect(find.textContaining('Podrá intentar a las'), findsOneWidget);
      await captura(tester, '17_bloqueo_15_minutos');
    });
  });
}

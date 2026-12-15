// Prueba robot del registro (HU_NTP_01 · SCRUM-18).
//
// Abre la app completa en un celular o emulador, llena la pantalla
// «Crear cuenta» como lo haría una persona y habla con el servidor real
// (gateway + servicio de cuentas + PostgreSQL). En GitHub Actions corre en un
// emulador Android; ver .github/workflows/registration.yml.
//
// Necesita el servidor de desarrollo encendido en API_BASE_URL
// (por defecto http://10.0.2.2:18000, que en el emulador es el computador).
import 'package:flutter/foundation.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/session/data/session_storage.dart';
import 'package:nutriplanta/main.dart';

import 'evidencia.dart';
import 'sesion_test.dart' show escribirTexto, esperarQueSeQuede;

const mensajeExito =
    'Su cuenta ha sido registrada correctamente. Puede iniciar sesión.';
const contrasena = 'Uva-Isabella7';

late final IntegrationTestWidgetsFlutterBinding binding;
var superficieConvertida = false;

/// Nombre de usuario que no se repite entre corridas.
String usuarioNuevo(String prefijo) =>
    '$prefijo${DateTime.now().microsecondsSinceEpoch % 100000000000}';

Finder get lista => find.byType(Scrollable).first;

/// Espera a que aparezca algo en pantalla, sin pasar de [limite].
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

/// Espera a que algo deje de verse (por ejemplo, un aviso que se cierra solo).
Future<void> esperarQueSeVaya(
  WidgetTester tester,
  Finder buscado, {
  Duration limite = const Duration(seconds: 15),
}) async {
  final fin = DateTime.now().add(limite);
  while (DateTime.now().isBefore(fin)) {
    await tester.pump(const Duration(milliseconds: 200));
    if (buscado.evaluate().isEmpty) return;
  }
  throw TestFailure('Siguió en pantalla: $buscado');
}

/// Busca un mensaje subiendo por la pantalla. La lista solo construye lo que
/// está cerca de la vista, así que un error de un campo de arriba no existe
/// hasta que la pantalla sube hasta él.
Future<void> buscarHaciaArriba(WidgetTester tester, Finder buscado) async {
  for (var intento = 0; intento < 25; intento++) {
    await tester.pump(const Duration(milliseconds: 200));
    if (buscado.evaluate().isNotEmpty) {
      await tester.ensureVisible(buscado.first);
      await tester.pump(const Duration(milliseconds: 300));
      return;
    }
    await tester.drag(lista, const Offset(0, 300));
  }
  throw TestFailure('No apareció en pantalla: $buscado');
}

/// Guarda una captura de pantalla como evidencia (solo en Android).
/// Si la captura falla, la prueba sigue: lo que se comprueba son los textos.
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

/// Abre la app (empieza en Iniciar sesión) y entra a «Crear cuenta».
/// La sesión se guarda en memoria para no mezclarse con otras pruebas.
Future<void> abrirApp(WidgetTester tester) async {
  historia('HU_NTP_01');
  await tester.pumpWidget(NutriplantaApp(storage: MemorySessionStorage()));
  await irARegistro(tester);
}

/// Desde Iniciar sesión, baja hasta «Registrarme» y lo toca.
Future<void> irARegistro(WidgetTester tester) async {
  await esperar(tester, find.byKey(const Key('login-list')));
  final listaLogin = find
      .descendant(
        of: find.byKey(const Key('login-list')),
        matching: find.byType(Scrollable),
      )
      .first;
  final boton = find.widgetWithText(OutlinedButton, 'Registrarme');
  await tester.scrollUntilVisible(boton, 300, scrollable: listaLogin);
  await tester.ensureVisible(boton);
  await tester.pump(const Duration(milliseconds: 300));
  await tester.tap(boton);
  await esperar(tester, find.text('Crear cuenta'));
}

/// Baja por la pantalla hasta que [buscado] quede completo a la vista.
Future<void> mostrar(WidgetTester tester, Finder buscado) async {
  await tester.scrollUntilVisible(buscado, 300, scrollable: lista);
  // La lista construye un poco más de lo que se ve: hay que terminar de
  // traerlo a la vista para que el toque caiga encima.
  await tester.ensureVisible(buscado);
  await tester.pump(const Duration(milliseconds: 300));
  // Que la lista haya dejado de deslizarse, o el toque solo la frena.
  await esperarQueSeQuede(tester, lista);
}

/// Escribe [valor] en el campo cuyo título es [etiqueta].
Future<void> escribir(
  WidgetTester tester,
  String etiqueta,
  String valor,
) async {
  await mostrar(tester, find.text(etiqueta));
  final bloque = find
      .ancestor(of: find.text(etiqueta), matching: find.byType(Column))
      .first;
  // Comprueba que el texto quedó completo (el teclado a veces pierde letras).
  await escribirTexto(
    tester,
    find.descendant(of: bloque, matching: find.byType(TextField)),
    valor,
  );
}

/// Cierra el teclado del celular y espera a que termine de bajar.
/// Mientras el teclado sube o baja, la pantalla cambia de tamaño y lo que el
/// robot iba a tocar se puede mover o salir de la vista.
Future<void> cerrarTeclado(WidgetTester tester) async {
  FocusManager.instance.primaryFocus?.unfocus();
  final fin = DateTime.now().add(const Duration(seconds: 5));
  while (DateTime.now().isBefore(fin)) {
    await tester.pump(const Duration(milliseconds: 200));
    if (tester.view.viewInsets.bottom == 0) break;
  }
  await tester.pump(const Duration(milliseconds: 300));
}

/// Toca [buscado]. Si justo antes del toque la pantalla se movió y ya no está
/// a la vista, lo vuelve a buscar (hasta 4 intentos).
Future<void> tocar(WidgetTester tester, Finder buscado) async {
  for (var intento = 1; ; intento++) {
    await mostrar(tester, buscado);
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

Future<void> llenarFormulario(
  WidgetTester tester, {
  required String nombre,
  required String usuario,
  required String rol,
}) async {
  await escribir(tester, 'Nombre completo', nombre);
  await escribir(tester, 'Nombre de usuario', usuario);
  await escribir(tester, 'Contraseña', contrasena);
  await escribir(tester, 'Confirmar contraseña', contrasena);
  await tocar(tester, find.text(rol));
  await tocar(tester, find.byType(Checkbox));
}

void main() {
  // Debe ir primero: conecta la prueba con el celular y con `flutter drive`.
  binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  // Al terminar cada prueba Flutter devuelve la pantalla a su estado normal,
  // así que cada prueba debe volver a prepararla para las capturas.
  setUp(() => superficieConvertida = false);

  group('Registro en la app móvil (HU_NTP_01)', () {
    tearDown(() => historia('FIN'));

    testWidgets(
      '1. La pantalla Crear cuenta abre y la política se puede leer',
      (tester) async {
        await abrirApp(tester);
        await captura(tester, '01_crear_cuenta');

        await tocar(tester, find.text('Leer la política'));
        await esperar(
          tester,
          find.text('Política de tratamiento de datos personales'),
        );
        expect(
          find.text('Versión 1.0 · 16 de noviembre de 2026'),
          findsOneWidget,
        );
        await captura(tester, '02_politica');

        await tester.tap(find.text('Atrás'));
        // Vuelve al formulario, en el mismo punto donde estaba.
        await esperar(tester, find.text('Leer la política'));
        await esperarQueSeVaya(
          tester,
          find.text('Política de tratamiento de datos personales'),
        );
      },
    );

    testWidgets('2. Sin datos ni política, muestra los errores y no registra', (
      tester,
    ) async {
      await abrirApp(tester);
      await tocar(tester, find.text('Registrarme'));
      await esperar(
        tester,
        find.text(
          'Debe aceptar la política de tratamiento de datos personales para registrarse.',
        ),
      );
      await buscarHaciaArriba(
        tester,
        find.text('Todos los campos obligatorios deben ser diligenciados.'),
      );
      expect(find.text(mensajeExito), findsNothing);
      await captura(tester, '03_errores_campos_vacios');
    });

    testWidgets('3. Contraseñas que no coinciden muestran su error', (
      tester,
    ) async {
      await abrirApp(tester);
      await escribir(tester, 'Nombre completo', 'Prueba Robot');
      await escribir(tester, 'Nombre de usuario', usuarioNuevo('err'));
      await escribir(tester, 'Contraseña', contrasena);
      await escribir(tester, 'Confirmar contraseña', 'Uva-Isabella8');
      await tocar(tester, find.byType(Checkbox));
      await tocar(tester, find.text('Registrarme'));
      await buscarHaciaArriba(
        tester,
        find.text('Las contraseñas no coinciden.'),
      );
      expect(find.text(mensajeExito), findsNothing);
      await captura(tester, '04_error_contrasenas');
    });

    testWidgets('4. Un agricultor se registra y llega a Iniciar sesión', (
      tester,
    ) async {
      await abrirApp(tester);
      await llenarFormulario(
        tester,
        nombre: 'Carlos Ramírez Robot',
        usuario: usuarioNuevo('agr'),
        rol: 'Agricultor',
      );
      await captura(tester, '05_agricultor_lleno');
      await tocar(tester, find.text('Registrarme'));
      await esperar(tester, find.text(mensajeExito));
      await esperar(tester, find.text('Iniciar sesión'));
      await captura(tester, '06_agricultor_registrado');
    });

    testWidgets('5. Un supervisor se registra y llega a Iniciar sesión', (
      tester,
    ) async {
      await abrirApp(tester);
      await llenarFormulario(
        tester,
        nombre: 'Laura Méndez Robot',
        usuario: usuarioNuevo('sup'),
        rol: 'Supervisor',
      );
      await tocar(tester, find.text('Registrarme'));
      await esperar(tester, find.text(mensajeExito));
      await esperar(tester, find.text('Iniciar sesión'));
      await captura(tester, '07_supervisor_registrado');
    });

    testWidgets('6. Un nombre de usuario repetido no se puede registrar', (
      tester,
    ) async {
      final usuario = usuarioNuevo('rep');
      await abrirApp(tester);
      await llenarFormulario(
        tester,
        nombre: 'Primera Persona',
        usuario: usuario,
        rol: 'Agricultor',
      );
      await tocar(tester, find.text('Registrarme'));
      await esperar(tester, find.text(mensajeExito));
      await esperar(tester, find.text('Iniciar sesión'));

      // Desde Iniciar sesión vuelve a Crear cuenta e intenta el mismo usuario.
      await esperarQueSeVaya(tester, find.text(mensajeExito));
      await irARegistro(tester);
      await llenarFormulario(
        tester,
        nombre: 'Segunda Persona',
        usuario: usuario,
        rol: 'Agricultor',
      );
      await tocar(tester, find.text('Registrarme'));
      await buscarHaciaArriba(
        tester,
        find.textContaining('ya lo tiene otra persona'),
      );
      expect(find.text(mensajeExito), findsNothing);
      await captura(tester, '08_usuario_repetido');
    });
  });
}

// Prueba robot de fincas y cultivos del supervisor en la app (HU_NTP_07 a
// HU_NTP_14 · SCRUM-37, 38, 39, 62, 49, 50, 51 y 61), contra el servidor real.
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/fincas/data/fincas_cache.dart';
import 'package:nutriplanta/features/session/data/session_storage.dart';
import 'package:nutriplanta/main.dart';

import 'evidencia.dart';
import 'sesion_test.dart'
    show
        captura,
        subir,
        cerrarTeclado,
        clave,
        esperar,
        iniciarSesion,
        listaSegundoPaso,
        supervisor,
        supervisorId,
        tocarEn,
        ultimoCodigo;
import 'sesion_test.dart' as sesion show binding;

Finder lista(String key) => find
    .descendant(of: find.byKey(Key(key)), matching: find.byType(Scrollable))
    .first;

Future<void> escribir(
  WidgetTester tester,
  String pantalla,
  Finder campo,
  String valor,
) async {
  await tester.scrollUntilVisible(campo, 200, scrollable: lista(pantalla));
  await tester.ensureVisible(campo);
  await tester.enterText(campo, valor);
  await tester.pump();
  await cerrarTeclado(tester);
}

Finder campo(String key) =>
    find.descendant(of: find.byKey(Key(key)), matching: find.byType(TextField));

Future<void> elegir(WidgetTester tester, String key, String opcion) async {
  await tocarEn(tester, lista('cultivo-form-list'), find.byKey(Key(key)));
  await tester.pumpAndSettle();
  await tester.tap(find.text(opcion).last);
  await tester.pumpAndSettle();
}

Future<void> entrarComoSupervisor(WidgetTester tester) async {
  await iniciarSesion(tester, supervisor, clave);
  await esperar(tester, find.text('Confirme que es usted'));
  await tocarEn(tester, listaSegundoPaso, find.text('Enviar código'));
  await esperar(tester, find.textContaining('Le enviamos el código'));
  final codigo = find.descendant(
    of: find.byKey(const Key('second-step-list')),
    matching: find.byType(TextField),
  );
  await tester.scrollUntilVisible(codigo, 200, scrollable: listaSegundoPaso);
  await tester.enterText(codigo, await ultimoCodigo(supervisorId));
  await tester.pump();
  await tocarEn(
    tester,
    listaSegundoPaso,
    find.widgetWithText(FilledButton, 'Verificar y entrar'),
  );
  await esperar(tester, find.textContaining(', Laura'));
}

void main() {
  sesion.binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  group('Fincas y cultivos del supervisor (HU_NTP_07 a HU_NTP_14)', () {
    tearDown(() => historia('FIN'));

    testWidgets(
      '11. Registra, consulta, edita y elimina una finca y un cultivo',
      (tester) async {
        var nombre =
            'Finca Robot ${DateTime.now().millisecondsSinceEpoch % 1000000}';
        await tester.pumpWidget(
          NutriplantaApp(
            storage: MemorySessionStorage(),
            fincasCache: MemoryFincasCache(),
          ),
        );
        await entrarComoSupervisor(tester);

        // M-08 Mis fincas desde la pestaña «Fincas».
        historia('HU_NTP_07');
        await tester.tap(find.text('Fincas'));
        await esperar(tester, find.text('Mis fincas'));
        await esperar(tester, find.byKey(const Key('registrar-finca')));
        await captura(tester, '17_mis_fincas');

        // M-09 Registrar finca.
        await tocarEn(
          tester,
          lista('fincas-list'),
          find.byKey(const Key('registrar-finca')),
        );
        await esperar(tester, find.text('Registrar finca'));
        await escribir(
          tester,
          'registrar-finca-list',
          campo('finca-nombre'),
          nombre,
        );
        await escribir(
          tester,
          'registrar-finca-list',
          campo('finca-ubicacion'),
          'Vereda El Lucero, Roldanillo',
        );
        await captura(tester, '18_registrar_finca');
        await tocarEn(
          tester,
          lista('registrar-finca-list'),
          find.byKey(const Key('guardar-finca')),
        );
        await esperar(
          tester,
          find.text('La finca fue registrada correctamente.'),
        );
        await esperar(tester, find.text(nombre));
        await captura(tester, '19_finca_registrada');

        // El nombre no se puede repetir en todo el sistema.
        await tocarEn(
          tester,
          lista('fincas-list'),
          find.byKey(const Key('registrar-finca')),
        );
        await esperar(tester, find.text('Registrar finca'));
        await escribir(
          tester,
          'registrar-finca-list',
          campo('finca-nombre'),
          nombre.toUpperCase(),
        );
        await escribir(
          tester,
          'registrar-finca-list',
          campo('finca-ubicacion'),
          'Otra',
        );
        await tocarEn(
          tester,
          lista('registrar-finca-list'),
          find.byKey(const Key('guardar-finca')),
        );
        await esperar(
          tester,
          find.text('Ya existe una finca registrada con ese nombre.'),
        );
        // La pantalla sube sola hasta el aviso; se espera a que termine de moverse.
        await tester.pump(const Duration(milliseconds: 800));
        await captura(tester, '20_finca_repetida');
        await tocarEn(
          tester,
          lista('registrar-finca-list'),
          find.widgetWithText(OutlinedButton, 'Cancelar'),
        );
        await esperar(tester, find.byKey(const Key('fincas-list')));

        // HU_NTP_08: la finca aparece en la lista con sus datos y abre su detalle.
        historia('HU_NTP_08');
        expect(find.textContaining('0 cultivos'), findsOneWidget);
        await captura(tester, '25_consultar_fincas');
        await tocarEn(
          tester,
          lista('fincas-list'),
          find.byKey(Key('finca-$nombre')),
        );
        await esperar(tester, find.text('Datos de la finca'));
        await captura(tester, '26_detalle_finca');
        await subir(tester, lista('detalle-finca-list'));
        await tester.tap(find.widgetWithText(TextButton, 'Mis fincas'));
        await esperar(tester, find.byKey(const Key('fincas-list')));

        // HU_NTP_09: «Editar» en Mis fincas abre el formulario de la finca (M-10).
        historia('HU_NTP_09');
        final tarjeta = find
            .ancestor(
              of: find.byKey(Key('finca-$nombre')),
              matching: find.byType(Column),
            )
            .first;
        await tocarEn(
          tester,
          lista('fincas-list'),
          find.descendant(of: tarjeta, matching: find.text('Editar')),
        );
        await esperar(tester, find.byKey(const Key('detalle-finca-list')));
        final anterior = nombre;
        nombre = '$anterior Norte';
        await escribir(
          tester,
          'detalle-finca-list',
          campo('finca-nombre'),
          nombre,
        );
        await escribir(
          tester,
          'detalle-finca-list',
          campo('finca-ubicacion'),
          'Vereda Morelia, Roldanillo',
        );
        await captura(tester, '27_editar_finca');
        await tocarEn(
          tester,
          lista('detalle-finca-list'),
          find.byKey(const Key('guardar-cambios-finca')),
        );
        await esperar(
          tester,
          find.text('La información de la finca fue actualizada correctamente.'),
        );
        await esperar(tester, find.byKey(Key('finca-$nombre')));
        // El detalle termina de cerrarse: su título todavía decía el nombre anterior.
        await tester.pump(const Duration(seconds: 1));
        expect(find.text(anterior), findsNothing);
        expect(find.textContaining('Vereda Morelia'), findsOneWidget);
        await captura(tester, '28_finca_actualizada');

        // M-10 Detalle de finca y M-12 Registrar cultivo.
        historia('HU_NTP_11');
        await tocarEn(
          tester,
          lista('fincas-list'),
          find.byKey(Key('finca-$nombre')),
        );
        await esperar(tester, find.text('Datos de la finca'));
        await tocarEn(
          tester,
          lista('detalle-finca-list'),
          find.byKey(const Key('detalle-registrar-cultivo')),
        );
        await esperar(
          tester,
          find.text('La fecha de registro se guarda sola.'),
        );
        await escribir(tester, 'cultivo-form-list', campo('cultivo-lote'), '3');
        await escribir(
          tester,
          'cultivo-form-list',
          find.byKey(const Key('cultivo-surco-inicial')),
          '10',
        );
        await escribir(
          tester,
          'cultivo-form-list',
          find.byKey(const Key('cultivo-surco-final')),
          '14',
        );
        await elegir(tester, 'cultivo-suelo', 'Franco arcilloso');
        await escribir(
          tester,
          'cultivo-form-list',
          campo('cultivo-edad'),
          '36',
        );
        await elegir(tester, 'cultivo-etapa', 'Floración');
        await captura(tester, '21_registrar_cultivo');
        await tocarEn(
          tester,
          lista('cultivo-form-list'),
          find.byKey(const Key('guardar-cultivo')),
        );
        await esperar(
          tester,
          find.text('El cultivo fue registrado correctamente.'),
        );
        await esperar(tester, find.text('1 registrados'));

        // M-11 Cultivos.
        historia('HU_NTP_12');
        await tocarEn(
          tester,
          lista('detalle-finca-list'),
          find.byKey(const Key('ir-cultivos')),
        );
        await esperar(tester, find.text('Lote 3 · Surcos 10 a 14'));
        expect(
          find.textContaining('Suelo franco arcilloso · 36 meses · Floración'),
          findsOneWidget,
        );
        await captura(tester, '22_cultivos');

        // HU_NTP_13: editar el cultivo con el mismo formulario.
        historia('HU_NTP_13');
        await tocarEn(
          tester,
          lista('cultivos-list'),
          find.byKey(const Key('editar-lote-3')),
        );
        await esperar(tester, find.text('Editar cultivo'));
        await escribir(
          tester,
          'cultivo-form-list',
          campo('cultivo-edad'),
          '37',
        );
        await captura(tester, '29_editar_cultivo');
        await tocarEn(
          tester,
          lista('cultivo-form-list'),
          find.widgetWithText(FilledButton, 'Guardar cambios'),
        );
        await esperar(
          tester,
          find.text(
            'La información del cultivo fue actualizada correctamente.',
          ),
        );
        await esperar(tester, find.textContaining('37 meses'));
        await captura(tester, '30_cultivo_actualizado');

        // M-11b Eliminar cultivo.
        historia('HU_NTP_14');
        await tocarEn(
          tester,
          lista('cultivos-list'),
          find.byKey(const Key('eliminar-lote-3')),
        );
        await esperar(
          tester,
          find.text('¿Está seguro de eliminar este cultivo?'),
        );
        await captura(tester, '23_eliminar_cultivo');
        await tester.tap(find.text('Sí, eliminar cultivo'));
        await esperar(
          tester,
          find.text('El cultivo fue eliminado correctamente.'),
        );
        await esperar(tester, find.text('No existen cultivos registrados.'));
        await captura(tester, '31_cultivo_eliminado');
        historia('HU_NTP_10');

        // Volver a Mis fincas y M-08b Eliminar finca.
        await tester.pump(const Duration(seconds: 1));
        await subir(tester, lista('cultivos-list'));
        await tester.tap(find.widgetWithText(TextButton, nombre));
        await esperar(tester, find.byKey(const Key('detalle-finca-list')));
        await tester.pump(const Duration(seconds: 1));
        await subir(tester, lista('detalle-finca-list'));
        await tester.tap(find.widgetWithText(TextButton, 'Mis fincas'));
        await esperar(tester, find.byKey(const Key('fincas-list')));
        await tocarEn(
          tester,
          lista('fincas-list'),
          find.byKey(Key('eliminar-$nombre')),
        );
        await esperar(
          tester,
          find.text('¿Está seguro de eliminar esta finca?'),
        );
        await captura(tester, '24_eliminar_finca');
        await tester.tap(find.text('Sí, eliminar finca'));
        await esperar(
          tester,
          find.text('La finca fue eliminada correctamente.'),
        );
        await captura(tester, '32_finca_eliminada');
        await tester.pump(const Duration(seconds: 1));
        expect(find.text(nombre), findsNothing);
      },
    );
  });
}

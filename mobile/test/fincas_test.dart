import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/fincas/data/fincas_cache.dart';
import 'package:nutriplanta/features/fincas/data/fincas_models.dart';
import 'package:nutriplanta/features/fincas/data/fincas_repository.dart';
import 'package:nutriplanta/features/fincas/data/fincas_store.dart';
import 'package:nutriplanta/features/fincas/view/mis_fincas_view.dart';
import 'package:nutriplanta/features/session/data/session_models.dart';
import 'package:nutriplanta/features/session/data/session_storage.dart';
import 'package:nutriplanta/features/session/session_controller.dart';

import 'session_test.dart' show FakeRepository, ok;

final creada = DateTime.utc(2026, 3, 12, 15);

Finca finca(
  String id,
  String nombre, {
  int cultivos = 0,
  int agricultores = 0,
}) => Finca(
  id: id,
  nombre: nombre,
  ubicacion: 'La Unión',
  descripcion: null,
  cultivos: cultivos,
  agricultores: agricultores,
  creada: creada,
);

Cultivo cultivo(
  String id,
  String lote, {
  int? inicial,
  int? fin,
  String suelo = 'Franco arcilloso',
  int edad = 36,
}) => Cultivo(
  id: id,
  fincaId: 'f1',
  fincaNombre: 'Finca El Recreo',
  lote: lote,
  surcoInicial: inicial,
  surcoFinal: fin,
  nombreCultivoId: 1,
  nombreCultivo: 'Uva Isabella',
  variedadId: 2,
  variedad: 'Isabella',
  sueloId: 3,
  suelo: suelo,
  etapaId: 4,
  etapa: 'Floración',
  edadMeses: edad,
  observaciones: null,
  registrado: creada,
);

const listas = Catalogo(
  cultivos: [Opcion(1, 'Uva Isabella')],
  variedades: [Opcion(2, 'Isabella')],
  suelos: [Opcion(3, 'Franco arcilloso'), Opcion(5, 'No lo sé')],
  etapas: [Opcion(4, 'Floración')],
);

/// Servidor falso en memoria, con las reglas que importan a la interfaz.
class FakeFincas implements FincasRepository {
  final fincas = <Finca>[];
  final cultivosDe = <String, List<Cultivo>>{};
  FincasFailure? next;
  final calls = <String>[];

  void _fail() {
    final failure = next;
    next = null;
    if (failure != null) throw failure;
  }

  @override
  Future<List<Finca>> misFincas() async {
    calls.add('lista');
    _fail();
    return [...fincas]..sort((a, b) => a.nombre.compareTo(b.nombre));
  }

  @override
  Future<Finca> detalle(String id) async =>
      fincas.firstWhere((f) => f.id == id);

  @override
  Future<Guardado<Finca>> registrar(FincaDatos d) async {
    calls.add('registrar:${d.nombre}:${d.ubicacion}:${d.descripcion}');
    _fail();
    final nueva = Finca(
      id: 'n${fincas.length}',
      nombre: d.nombre,
      ubicacion: d.ubicacion,
      descripcion: d.descripcion,
      cultivos: 0,
      agricultores: 0,
      creada: creada,
    );
    fincas.add(nueva);
    return Guardado('La finca fue registrada correctamente.', nueva);
  }

  @override
  Future<Guardado<Finca>> actualizar(String id, FincaDatos d) async {
    calls.add('actualizar:$id:${d.nombre}');
    _fail();
    final i = fincas.indexWhere((f) => f.id == id);
    final f = fincas[i];
    fincas[i] = Finca(
      id: id,
      nombre: d.nombre,
      ubicacion: d.ubicacion,
      descripcion: d.descripcion,
      cultivos: f.cultivos,
      agricultores: f.agricultores,
      creada: f.creada,
    );
    return Guardado(
      'La información de la finca fue actualizada correctamente.',
      fincas[i],
    );
  }

  @override
  Future<String> eliminar(String id) async {
    calls.add('eliminar:$id');
    _fail();
    fincas.removeWhere((f) => f.id == id);
    return 'La finca fue eliminada correctamente.';
  }

  @override
  Future<Catalogo> catalogo() async => listas;

  @override
  Future<List<Cultivo>> cultivos(String fincaId) async {
    _fail();
    return [...?cultivosDe[fincaId]];
  }

  @override
  Future<Guardado<Cultivo>> registrarCultivo(CultivoDatos d) async {
    calls.add(jsonEncode(d.toJson()));
    _fail();
    final nuevo = cultivo(
      'c${calls.length}',
      d.lote,
      inicial: d.surcoInicial,
      fin: d.surcoFinal,
      edad: d.edadMeses!,
    );
    cultivosDe.putIfAbsent(d.fincaId!, () => []).add(nuevo);
    return Guardado('El cultivo fue registrado correctamente.', nuevo);
  }

  @override
  Future<Guardado<Cultivo>> actualizarCultivo(String id, CultivoDatos d) async {
    calls.add('editar:$id:${jsonEncode(d.toJson())}');
    _fail();
    final lista = cultivosDe[d.fincaId]!;
    final i = lista.indexWhere((c) => c.id == id);
    lista[i] = cultivo(
      id,
      d.lote,
      inicial: d.surcoInicial,
      fin: d.surcoFinal,
      edad: d.edadMeses!,
    );
    return Guardado(
      'La información del cultivo fue actualizada correctamente.',
      lista[i],
    );
  }

  @override
  Future<String> eliminarCultivo(String id) async {
    calls.add('eliminarCultivo:$id');
    _fail();
    for (final lista in cultivosDe.values) {
      lista.removeWhere((c) => c.id == id);
    }
    return 'El cultivo fue eliminado correctamente.';
  }
}

class Tokens implements AccessTokens {
  @override
  String? accessToken = 'a1';
  int renewals = 0;
  Object? renewError;

  @override
  Future<String?> renewAccess() async {
    renewals++;
    if (renewError != null) throw renewError!;
    return accessToken = 'a2';
  }
}

void phone(WidgetTester tester) {
  tester.view.physicalSize = const Size(1080, 2400);
  tester.view.devicePixelRatio = 2.75;
  addTearDown(tester.view.reset);
}

Future<void> see(WidgetTester tester, Finder target, String list) async {
  if (target.evaluate().isEmpty) {
    await tester.scrollUntilVisible(
      target,
      150,
      scrollable: find
          .descendant(
            of: find.byKey(Key(list)),
            matching: find.byType(Scrollable),
          )
          .first,
    );
  }
  await tester.ensureVisible(target);
  await tester.pumpAndSettle();
}

Future<void> tap(WidgetTester tester, Finder target, String list) async {
  // Como cuando la persona cierra el teclado antes de tocar el botón.
  FocusManager.instance.primaryFocus?.unfocus();
  await tester.pumpAndSettle();
  await see(tester, target, list);
  await tester.tap(target);
  await tester.pumpAndSettle();
}

Finder textoEn(String key) =>
    find.descendant(of: find.byKey(Key(key)), matching: find.byType(TextField));

void main() {
  group('Textos de las tarjetas', () {
    test('surcos, suelo, plural y fecha como en el prototipo', () {
      expect(
        cultivo('a', '3', inicial: 10, fin: 14).titulo,
        'Lote 3 · Surcos 10 a 14',
      );
      expect(cultivo('a', '5', inicial: 4, fin: 4).titulo, 'Lote 5 · Surco 4');
      expect(cultivo('a', '2').titulo, 'Lote 2 · Surco: No Disponible');
      expect(
        cultivo('a', '2').lineaEstado,
        'Suelo franco arcilloso · 36 meses · Floración',
      );
      expect(
        cultivo('a', '2', suelo: 'No lo sé', edad: 1).lineaEstado,
        'Suelo: no lo sé · 1 mes · Floración',
      );
      expect(cultivo('a', '2').registradoEl, 'Registrado el 12 mar. 2026');
      expect(
        finca('f', 'X', cultivos: 4, agricultores: 1).resumen,
        'La Unión · 4 cultivos · 1 agricultor',
      );
      expect(fechaCorta(DateTime.utc(2026, 9, 3, 15)), '3 sept. 2026');
    });
  });

  group('HttpFincasRepository', () {
    test('envía el token, lo renueva una vez si venció y reintenta', () async {
      final tokens = Tokens();
      final seen = <String?>[];
      final client = MockClient((request) async {
        seen.add(request.headers['Authorization']);
        if (request.headers['Authorization'] == 'Bearer a1') {
          return http.Response('{"error":"token_expired"}', 401);
        }
        return http.Response.bytes(
          utf8.encode(
            jsonEncode({
              'items': [finca('f1', 'Finca El Recreo').toJson()],
              'message': null,
            }),
          ),
          200,
          headers: {'content-type': 'application/json; charset=utf-8'},
        );
      });
      final repo = HttpFincasRepository(client, Uri.parse('http://gw'), tokens);
      final fincas = await repo.misFincas();
      expect(fincas.single.nombre, 'Finca El Recreo');
      expect(seen, ['Bearer a1', 'Bearer a2']);
      expect(tokens.renewals, 1);
    });

    test(
      'muestra el texto del servidor, o el de error técnico si falla',
      () async {
        var status = 409;
        final client = MockClient((request) async {
          expect(request.url.path, '/api/v1/fincas');
          expect(jsonDecode(request.body), {
            'nombre': 'La Unión',
            'ubicacion': 'Toro',
            'descripcion': null,
          });
          return http.Response.bytes(
            utf8.encode(
              jsonEncode({
                'message': FincasTexts.fincaDuplicada,
                'field': 'nombre',
              }),
            ),
            status,
          );
        });
        final repo = HttpFincasRepository(
          client,
          Uri.parse('http://gw'),
          Tokens(),
        );
        const datos = FincaDatos(nombre: 'La Unión', ubicacion: 'Toro');
        await expectLater(
          repo.registrar(datos),
          throwsA(
            isA<FincasFailure>().having((f) => (f.message, f.field), 'texto', (
              FincasTexts.fincaDuplicada,
              'nombre',
            )),
          ),
        );
        status = 500;
        await expectLater(
          repo.registrar(datos),
          throwsA(
            isA<FincasFailure>().having(
              (f) => f.message,
              'texto',
              FincasTexts.fallaRegistrarFinca,
            ),
          ),
        );
      },
    );

    test('sin señal: falla marcada como «sin conexión»', () async {
      final client = MockClient(
        (_) async => throw const SocketException('sin red'),
      );
      final repo = HttpFincasRepository(
        client,
        Uri.parse('http://gw'),
        Tokens(),
      );
      await expectLater(
        repo.eliminarCultivo('c1'),
        throwsA(
          isA<FincasFailure>().having(
            (f) => (f.offline, f.message),
            'offline',
            (true, FincasTexts.fallaEliminarCultivo),
          ),
        ),
      );
    });

    test('si el servidor ya no acepta la sesión, avisa que expiró', () async {
      final tokens = Tokens()
        ..renewError = SessionFailure('invalid_token', 'x');
      final client = MockClient((_) async => http.Response('{}', 401));
      final repo = HttpFincasRepository(client, Uri.parse('http://gw'), tokens);
      await expectLater(
        repo.misFincas(),
        throwsA(
          isA<FincasFailure>().having(
            (f) => f.message,
            'texto',
            FincasTexts.sesionVencida,
          ),
        ),
      );
    });
  });

  group('Copia en el teléfono (DAS 4.5)', () {
    test(
      'guarda lo que llega y lo muestra sin señal; otra persona no lo ve',
      () async {
        final server = FakeFincas()..fincas.add(finca('f1', 'Finca El Recreo'));
        server.cultivosDe['f1'] = [cultivo('c1', '3')];
        final cache = MemoryFincasCache();
        final store = FincasStore(server, cache, 'sup-1');
        expect((await store.misFincas()).offline, isFalse);
        await store.cultivos('f1');
        await store.catalogo();

        server.next = const FincasFailure('x', offline: true);
        final sinSenal = await store.misFincas();
        expect(
          (sinSenal.offline, sinSenal.data.single.nombre),
          (true, 'Finca El Recreo'),
        );
        server.next = const FincasFailure('x', offline: true);
        expect((await store.cultivos('f1')).data.single.lote, '3');

        final otro = FincasStore(server, cache, 'sup-2');
        server.next = const FincasFailure(
          FincasTexts.fallaConsultarFincas,
          offline: true,
        );
        await expectLater(otro.misFincas(), throwsA(isA<FincasFailure>()));
      },
    );

    test(
      'un error del servidor no se tapa con la copia, y eliminar la quita',
      () async {
        final server = FakeFincas()..fincas.add(finca('f1', 'Finca El Recreo'));
        final cache = MemoryFincasCache();
        final store = FincasStore(server, cache, 'sup-1');
        await store.misFincas();
        server.next = const FincasFailure(
          FincasTexts.fallaConsultarFincas,
          status: 500,
        );
        await expectLater(store.misFincas(), throwsA(isA<FincasFailure>()));
        await store.eliminar('f1');
        expect(cache.data!['fincas'], isEmpty);
        final vacia = await store.misFincas();
        expect(vacia.message, FincasTexts.sinFincas);
      },
    );
  });

  group('Sesión', () {
    test('al cerrar sesión se borra la copia de fincas', () async {
      final cache = MemoryFincasCache()..data = {'user': '1', 'fincas': []};
      final session = SessionController(
        FakeRepository(),
        MemorySessionStorage(),
        clearLocalData: cache.clear,
      );
      await session.complete(ok);
      await session.logout();
      expect(cache.data, isNull);
    });

    test(
      'sin señal abre con la persona guardada; el servidor la renueva después',
      () async {
        final storage = MemorySessionStorage();
        final repo = FakeRepository();
        final session = SessionController(repo, storage);
        await session.complete(ok);
        repo.refreshError = SessionFailure('network', 'x');
        final otra = SessionController(repo, storage);
        await otra.restore();
        expect(
          (otra.user?.fullName, otra.offline, otra.accessToken),
          ('Carlos Ramírez', true, null),
        );
        repo.refreshError = null;
        final renewals = await Future.wait([
          otra.renewAccess(),
          otra.renewAccess(),
        ]);
        expect(renewals, ['a1', 'a1']);
        expect(
          repo.calls.where((c) => c.startsWith('refresh')).length,
          2,
        ); // restore + una renovación
        expect(otra.offline, isFalse);
      },
    );

    test('si el servidor rechaza la renovación, se cierra y avisa', () async {
      final cache = MemoryFincasCache()..data = {'user': '1'};
      final repo = FakeRepository();
      final session = SessionController(
        repo,
        MemorySessionStorage(),
        clearLocalData: cache.clear,
      );
      await session.complete(ok);
      repo.refreshError = SessionFailure('invalid_token', 'x');
      await expectLater(session.renewAccess(), throwsA(isA<SessionFailure>()));
      expect(
        (session.user, session.farewell, cache.data),
        (null, SessionTexts.expired, null),
      );
    });
  });

  group('Pantallas', () {
    late FakeFincas server;
    late FincasStore store;

    setUp(() {
      server = FakeFincas();
      store = FincasStore(server, MemoryFincasCache(), 'sup-1');
    });

    Future<void> abrir(WidgetTester tester) async {
      phone(tester);
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(body: MisFincasView(store: store)),
        ),
      );
      await tester.pumpAndSettle();
    }

    testWidgets('M-08 vacía y M-09 registra con validación y mensaje', (
      tester,
    ) async {
      await abrir(tester);
      expect(find.text(FincasTexts.sinFincas), findsOneWidget);
      await tester.tap(find.byKey(const Key('registrar-finca')));
      await tester.pumpAndSettle();
      expect(
        find.text(
          'Registre la finca para después agregar sus cultivos e invitar a los agricultores.',
        ),
        findsOneWidget,
      );
      expect(
        find.text('No puede repetir el nombre de otra finca.'),
        findsOneWidget,
      );

      await tap(
        tester,
        find.byKey(const Key('guardar-finca')),
        'registrar-finca-list',
      );
      await see(
        tester,
        find.text(FincasTexts.obligatorios),
        'registrar-finca-list',
      );
      expect(find.text(FincasTexts.obligatorios), findsOneWidget);

      await tester.enterText(textoEn('finca-nombre'), 'La');
      await tester.enterText(textoEn('finca-ubicacion'), 'Toro, Valle');
      await tap(
        tester,
        find.byKey(const Key('guardar-finca')),
        'registrar-finca-list',
      );
      expect(find.text(FincasTexts.nombreLargo), findsOneWidget);

      await tester.enterText(textoEn('finca-nombre'), '  Finca El Recreo ');
      await tap(
        tester,
        find.byKey(const Key('guardar-finca')),
        'registrar-finca-list',
      );
      expect(
        server.calls,
        contains('registrar:Finca El Recreo:Toro, Valle:null'),
      );
      expect(
        find.text('La finca fue registrada correctamente.'),
        findsOneWidget,
      );
      expect(find.text('Finca El Recreo'), findsOneWidget);
      expect(
        find.text(
          'Toro, Valle · 0 cultivos · 0 agricultores\nCreada el 12 mar. 2026',
        ),
        findsOneWidget,
      );
    });

    testWidgets('M-09 muestra el nombre repetido debajo del campo', (
      tester,
    ) async {
      await abrir(tester);
      await tester.tap(find.byKey(const Key('registrar-finca')));
      await tester.pumpAndSettle();
      await tester.enterText(textoEn('finca-nombre'), 'Finca El Recreo');
      await tester.enterText(textoEn('finca-ubicacion'), 'Toro');
      server.next = const FincasFailure(
        FincasTexts.fincaDuplicada,
        field: 'nombre',
        status: 409,
      );
      await tap(
        tester,
        find.byKey(const Key('guardar-finca')),
        'registrar-finca-list',
      );
      await see(
        tester,
        find.text(FincasTexts.fincaDuplicada),
        'registrar-finca-list',
      );
      expect(find.text(FincasTexts.fincaDuplicada), findsOneWidget);
    });

    testWidgets('M-08b confirma, avisa si tiene cultivos y elimina', (
      tester,
    ) async {
      server.fincas.addAll([
        finca('f1', 'Finca El Recreo', cultivos: 1),
        finca('f2', 'Finca Los Guayacanes'),
      ]);
      await abrir(tester);
      await tap(
        tester,
        find.byKey(const Key('eliminar-Finca El Recreo')),
        'fincas-list',
      );
      expect(find.text('¿Está seguro de eliminar esta finca?'), findsOneWidget);
      expect(
        find.text(
          'Si la finca tiene cultivos, no se puede eliminar: primero hay que eliminar sus cultivos.',
        ),
        findsOneWidget,
      );
      server.next = const FincasFailure(
        'La finca posee cultivos asociados y no puede eliminarse.',
        status: 409,
      );
      await tester.tap(find.text('Sí, eliminar finca'));
      await tester.pumpAndSettle();
      expect(
        find.text('La finca posee cultivos asociados y no puede eliminarse.'),
        findsOneWidget,
      );

      await tap(
        tester,
        find.byKey(const Key('eliminar-Finca Los Guayacanes')),
        'fincas-list',
      );
      await tester.tap(find.text('Cancelar'));
      await tester.pumpAndSettle();
      expect(server.calls.where((c) => c == 'eliminar:f2'), isEmpty);
      await tap(
        tester,
        find.byKey(const Key('eliminar-Finca Los Guayacanes')),
        'fincas-list',
      );
      await tester.tap(find.text('Sí, eliminar finca'));
      await tester.pumpAndSettle();
      expect(
        find.text('La finca fue eliminada correctamente.'),
        findsOneWidget,
      );
      expect(find.text('Finca Los Guayacanes'), findsNothing);
    });

    testWidgets('M-10 edita los datos y vuelve con el mensaje', (tester) async {
      server.fincas.add(finca('f1', 'Finca El Recreo', cultivos: 2));
      await abrir(tester);
      await tester.tap(find.text('Editar'));
      await tester.pumpAndSettle();
      expect(
        find.text(
          'Aquí administra esta finca: sus cultivos, las personas que trabajan en ella y sus datos.',
        ),
        findsOneWidget,
      );
      expect(find.text('2 registrados'), findsOneWidget);
      await see(tester, textoEn('finca-nombre'), 'detalle-finca-list');
      await tester.enterText(textoEn('finca-nombre'), 'Finca El Recreo Norte');
      await tap(
        tester,
        find.byKey(const Key('guardar-cambios-finca')),
        'detalle-finca-list',
      );
      expect(server.calls, contains('actualizar:f1:Finca El Recreo Norte'));
      expect(
        find.text('La información de la finca fue actualizada correctamente.'),
        findsOneWidget,
      );
      expect(find.text('Finca El Recreo Norte'), findsOneWidget);
    });

    testWidgets('M-11 lista, M-12 registra y edita, M-11b elimina', (
      tester,
    ) async {
      server.fincas.add(finca('f1', 'Finca El Recreo'));
      server.cultivosDe['f1'] = [];
      await abrir(tester);
      await tester.tap(find.byKey(const Key('finca-Finca El Recreo')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('ir-cultivos')));
      await tester.pumpAndSettle();
      expect(find.text(FincasTexts.sinCultivos), findsOneWidget);

      await tester.tap(find.byKey(const Key('registrar-cultivo')));
      await tester.pumpAndSettle();
      expect(find.text('La fecha de registro se guarda sola.'), findsOneWidget);
      // Finca, cultivo y variedad ya vienen elegidos.
      expect(
        find.descendant(
          of: find.byKey(const Key('cultivo-finca')),
          matching: find.text('Finca El Recreo'),
        ),
        findsOneWidget,
      );
      expect(
        find.descendant(
          of: find.byKey(const Key('cultivo-nombre')),
          matching: find.text('Uva Isabella'),
        ),
        findsOneWidget,
      );

      await tester.enterText(textoEn('cultivo-lote'), '3');
      await see(
        tester,
        find.byKey(const Key('cultivo-surco-inicial')),
        'cultivo-form-list',
      );
      await tester.enterText(
        find.byKey(const Key('cultivo-surco-inicial')),
        '14',
      );
      await tap(
        tester,
        find.byKey(const Key('guardar-cultivo')),
        'cultivo-form-list',
      );
      await see(
        tester,
        find.text(FincasTexts.obligatorios),
        'cultivo-form-list',
      );
      expect(find.text(FincasTexts.obligatorios), findsOneWidget);
      await see(
        tester,
        find.text(FincasTexts.surcosIncompletos),
        'cultivo-form-list',
      );
      expect(find.text(FincasTexts.surcosIncompletos), findsOneWidget);

      await tester.enterText(
        find.byKey(const Key('cultivo-surco-final')),
        '10',
      );
      await see(
        tester,
        find.byKey(const Key('cultivo-suelo')),
        'cultivo-form-list',
      );
      await tester.tap(find.byKey(const Key('cultivo-suelo')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Franco arcilloso').last);
      await tester.pumpAndSettle();
      await see(
        tester,
        find.byKey(const Key('cultivo-etapa')),
        'cultivo-form-list',
      );
      await tester.tap(find.byKey(const Key('cultivo-etapa')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Floración').last);
      await tester.pumpAndSettle();
      await see(tester, textoEn('cultivo-edad'), 'cultivo-form-list');
      await tester.enterText(textoEn('cultivo-edad'), '36');
      await tap(
        tester,
        find.byKey(const Key('guardar-cultivo')),
        'cultivo-form-list',
      );
      await see(
        tester,
        find.text(FincasTexts.surcoFinalMenor),
        'cultivo-form-list',
      );
      expect(find.text(FincasTexts.surcoFinalMenor), findsOneWidget);

      await see(
        tester,
        find.byKey(const Key('cultivo-surco-final')),
        'cultivo-form-list',
      );
      await tester.enterText(
        find.byKey(const Key('cultivo-surco-final')),
        '18',
      );
      await tap(
        tester,
        find.byKey(const Key('guardar-cultivo')),
        'cultivo-form-list',
      );
      expect(jsonDecode(server.calls.last), containsPair('surco_final', 18));
      expect(
        find.text('El cultivo fue registrado correctamente.'),
        findsOneWidget,
      );
      expect(find.text('Lote 3 · Surcos 14 a 18'), findsOneWidget);

      await tester.tap(find.byKey(const Key('editar-lote-3')));
      await tester.pumpAndSettle();
      expect(find.text('Editar cultivo'), findsOneWidget);
      await see(tester, textoEn('cultivo-edad'), 'cultivo-form-list');
      await tester.enterText(textoEn('cultivo-edad'), '37');
      server.next = const FincasFailure(
        FincasTexts.surcosCruzados,
        field: 'surcos',
        status: 409,
      );
      await tap(tester, find.text('Guardar cambios'), 'cultivo-form-list');
      await see(
        tester,
        find.text(FincasTexts.surcosCruzados),
        'cultivo-form-list',
      );
      expect(find.text(FincasTexts.surcosCruzados), findsOneWidget);
      await tap(tester, find.text('Guardar cambios'), 'cultivo-form-list');
      expect(
        find.text('La información del cultivo fue actualizada correctamente.'),
        findsOneWidget,
      );
      expect(find.textContaining('37 meses'), findsOneWidget);

      await tester.tap(find.byKey(const Key('eliminar-lote-3')));
      await tester.pumpAndSettle();
      expect(
        find.text('Si el cultivo ya tiene diagnósticos, no se puede eliminar.'),
        findsOneWidget,
      );
      await tester.tap(find.text('Sí, eliminar cultivo'));
      await tester.pumpAndSettle();
      expect(
        find.text('El cultivo fue eliminado correctamente.'),
        findsOneWidget,
      );
      expect(find.text(FincasTexts.sinCultivos), findsOneWidget);
    });

    testWidgets('sin señal muestra la copia, avisa y no deja eliminar', (
      tester,
    ) async {
      server.fincas.add(finca('f1', 'Finca El Recreo'));
      await store.misFincas();
      server.next = const FincasFailure(
        FincasTexts.fallaConsultarFincas,
        offline: true,
      );
      await abrir(tester);
      expect(find.text(FincasTexts.sinConexion), findsOneWidget);
      expect(find.text('Finca El Recreo'), findsOneWidget);
      final eliminar = tester.widget<OutlinedButton>(
        find.descendant(
          of: find.byKey(const Key('eliminar-Finca El Recreo')),
          matching: find.byType(OutlinedButton),
        ),
      );
      expect(eliminar.onPressed, isNull);
    });
  });
}

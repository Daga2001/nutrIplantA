import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/profile/mi_perfil_page.dart';
import 'package:nutriplanta/features/profile/security_repository.dart';
import 'package:nutriplanta/features/session/data/session_models.dart';

const laura = SessionUser(id: 's', fullName: 'Laura Méndez', role: 'SUPERVISOR');

class FakeSeguridad implements SecurityRepository {
  Seguridad actual = const Seguridad(dosPasos: false, siempreActiva: false, correo: false, celular: null, appCodigos: false);
  final calls = <String>[];
  PerfilFailure? next;

  void _fail() {
    final f = next;
    next = null;
    if (f != null) throw f;
  }

  Seguridad _con({bool? dosPasos, String? celular, bool? app}) => actual = Seguridad(
    dosPasos: dosPasos ?? actual.dosPasos,
    siempreActiva: actual.siempreActiva,
    correo: actual.correo,
    celular: celular ?? actual.celular,
    appCodigos: app ?? actual.appCodigos,
    message: PerfilTexts.ok,
  );

  @override
  Future<Seguridad> estado() async => actual;

  @override
  Future<Seguridad> dosPasos(bool activo) async {
    calls.add('dos:$activo');
    _fail();
    return _con(dosPasos: activo);
  }

  @override
  Future<(String, int)> enviarCodigo(String celular) async {
    calls.add('sms:$celular');
    _fail();
    return ('Listo. Le enviamos el código por mensaje de texto al celular terminado en 4567.', 30);
  }

  @override
  Future<Seguridad> verificarCelular(String celular, String codigo) async {
    calls.add('verificar:$celular:$codigo');
    _fail();
    return _con(celular: '4567');
  }

  @override
  Future<AppCodigos> iniciarApp() async => const AppCodigos('JBSW Y3DP EHPK 3PXP', 'otpauth://x', <int>[
    0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0, 0, 0, 0x0d, 0x49, 0x48, 0x44, 0x52, 0, 0, 0, 1, 0, 0, 0, 1, 8,
    6, 0, 0, 0, 0x1f, 0x15, 0xc4, 0x89, 0, 0, 0, 0x0d, 0x49, 0x44, 0x41, 0x54, 0x78, 0x9c, 0x63, 0xf8, 0xcf, 0xc0,
    0xf0, 0x1f, 0, 0x05, 0, 0x01, 0xff, 0x56, 0xb5, 0x1e, 0x3a, 0, 0, 0, 0, 0x49, 0x45, 0x4e, 0x44, 0xae, 0x42, 0x60,
    0x82,
  ]);

  @override
  Future<Seguridad> activarApp(String codigo) async {
    calls.add('app:$codigo');
    _fail();
    return _con(app: true);
  }
}

void phone(WidgetTester tester) {
  tester.view.physicalSize = const Size(1080, 2400);
  tester.view.devicePixelRatio = 2.75;
  addTearDown(tester.view.reset);
}

Finder campo(String key) => find.descendant(of: find.byKey(Key(key)), matching: find.byType(TextField));

Future<void> tap(WidgetTester tester, Finder target) async {
  FocusManager.instance.primaryFocus?.unfocus();
  await tester.pumpAndSettle();
  await tester.ensureVisible(target);
  await tester.pumpAndSettle();
  await tester.tap(target);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('comprueba el celular por SMS y enciende la verificación en dos pasos', (tester) async {
    phone(tester);
    final repo = FakeSeguridad();
    await tester.pumpWidget(MaterialApp(home: MiPerfilPage(repository: repo, user: laura)));
    await tester.pumpAndSettle();
    expect(find.text('Supervisor'), findsOneWidget);
    expect(find.text('Sin celular comprobado'), findsOneWidget);

    await tap(tester, find.byKey(const Key('perfil-enviar-sms')));
    expect(find.text(PerfilTexts.celularMal), findsOneWidget);
    await tester.enterText(campo('perfil-celular'), '300 123 4567');
    await tap(tester, find.byKey(const Key('perfil-enviar-sms')));
    expect(repo.calls, contains('sms:300 123 4567'));
    expect(find.textContaining('terminado en 4567.'), findsOneWidget);
    expect(find.textContaining('Enviar código por SMS (30 s)'), findsOneWidget);

    await tester.enterText(campo('perfil-codigo'), '123456');
    await tap(tester, find.byKey(const Key('perfil-guardar')));
    expect(repo.calls, contains('verificar:300 123 4567:123456'));
    expect(find.text(PerfilTexts.ok), findsOneWidget);
    expect(find.text('Celular terminado en 4567'), findsOneWidget);

    await tap(tester, find.byKey(const Key('perfil-dos-pasos')));
    expect(repo.calls.last, 'dos:true');
    expect(tester.widget<Switch>(find.byKey(const Key('perfil-dos-pasos'))).value, isTrue);
    await tester.pump(const Duration(seconds: 31));
  });

  testWidgets('muestra el error del servidor y «Siempre activa» para administradores', (tester) async {
    phone(tester);
    final repo = FakeSeguridad()..next = const PerfilFailure('El código de verificación no es válido.', field: 'codigo');
    await tester.pumpWidget(MaterialApp(home: MiPerfilPage(repository: repo, user: laura)));
    await tester.pumpAndSettle();
    await tester.enterText(campo('perfil-celular'), '3001234567');
    await tester.enterText(campo('perfil-codigo'), '000000');
    await tap(tester, find.byKey(const Key('perfil-guardar')));
    expect(find.text('El código de verificación no es válido.'), findsOneWidget);

    final admin = FakeSeguridad()
      ..actual = const Seguridad(dosPasos: true, siempreActiva: true, correo: true, celular: null, appCodigos: false);
    await tester.pumpWidget(MaterialApp(home: MiPerfilPage(key: UniqueKey(), repository: admin, user: laura)));
    await tester.pumpAndSettle();
    expect(find.text('Siempre activa'), findsOneWidget);
    expect(find.byType(Switch), findsNothing);
  });

  testWidgets('M-20e muestra la clave y activa la app de códigos', (tester) async {
    phone(tester);
    final repo = FakeSeguridad();
    await tester.pumpWidget(MaterialApp(home: MiPerfilPage(repository: repo, user: laura)));
    await tester.pumpAndSettle();
    await tap(tester, find.byKey(const Key('perfil-app-codigos')));
    expect(find.text('Configurar la app de códigos'), findsOneWidget);
    expect(find.text('JBSW Y3DP EHPK 3PXP'), findsOneWidget);
    await tap(tester, find.byKey(const Key('app-codigos-activar')));
    expect(find.text(PerfilTexts.appCodigoFalta), findsOneWidget);
    await tester.enterText(campo('app-codigos-codigo'), '305118');
    await tap(tester, find.byKey(const Key('app-codigos-activar')));
    expect(repo.calls.last, 'app:305118');
    expect(find.text(PerfilTexts.ok), findsOneWidget);
    expect(find.text('Configurada'), findsOneWidget);
  });
}

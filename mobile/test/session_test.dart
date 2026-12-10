import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/home/home_shell.dart';
import 'package:nutriplanta/features/session/data/session_models.dart';
import 'package:nutriplanta/features/session/data/session_repository.dart';
import 'package:nutriplanta/features/session/data/session_storage.dart';
import 'package:nutriplanta/features/session/session_controller.dart';
import 'package:nutriplanta/features/session/view/login_page.dart';

const carlos = SessionUser(id: '1', fullName: 'Carlos Ramírez', role: 'AGRICULTOR');
const ok = Authenticated(
  user: carlos,
  accessToken: 'a1',
  refreshToken: 'r1',
  message: 'Inicio de sesión realizado correctamente.',
);

class FakeRepository implements SessionRepository {
  Object? loginResult;
  SessionFailure? loginError;
  final calls = <String>[];
  final verifyResults = <Object>[];
  SessionFailure? logoutError;
  SessionFailure? refreshError;

  @override
  Future<Object> login(String identifier, String password, bool remember) async {
    calls.add('login:$identifier:$remember');
    if (loginError != null) throw loginError!;
    return loginResult!;
  }

  @override
  Future<CodeSent> sendCode(String challengeId, SecondStepMethod method) async {
    calls.add('send:${method.name}');
    return const CodeSent('Listo. Le enviamos el código a su correo car•••@correo.com.', 30);
  }

  @override
  Future<Authenticated> verify(String id, SecondStepMethod method, String code) async {
    calls.add('verify:${method.name}:$code');
    final next = verifyResults.removeAt(0);
    if (next is SessionFailure) throw next;
    return next as Authenticated;
  }

  @override
  Future<Authenticated> refresh(String refreshToken) async {
    calls.add('refresh:$refreshToken');
    if (refreshError != null) throw refreshError!;
    return ok;
  }

  @override
  Future<String> logout(String refreshToken) async {
    calls.add('logout:$refreshToken');
    if (logoutError != null) throw logoutError!;
    return SessionTexts.logoutOk;
  }
}

class Harness extends StatefulWidget {
  const Harness(this.session, {super.key});
  final SessionController session;
  @override
  State<Harness> createState() => _HarnessState();
}

class _HarnessState extends State<Harness> {
  final key = GlobalKey<NavigatorState>();
  @override
  void initState() {
    super.initState();
    widget.session.addListener(() {
      key.currentState?.popUntil((r) => r.isFirst);
      setState(() {});
    });
  }

  @override
  Widget build(BuildContext context) => MaterialApp(
    navigatorKey: key,
    home: widget.session.user != null
        ? HomeShell(session: widget.session)
        : LoginPage(session: widget.session, onRegister: () {}, onForgotPassword: () {}),
  );
}

Future<SessionController> open(WidgetTester tester, FakeRepository repo, [MemorySessionStorage? storage]) async {
  // Tamaño de un celular común (393 × 873 puntos).
  tester.view.physicalSize = const Size(1080, 2400);
  tester.view.devicePixelRatio = 2.75;
  addTearDown(tester.view.reset);
  final session = SessionController(repo, storage ?? MemorySessionStorage());
  await session.restore();
  await tester.pumpWidget(Harness(session));
  await tester.pumpAndSettle();
  return session;
}

/// Baja por la lista [key] hasta que [target] quede a la vista.
Future<void> see(WidgetTester tester, Finder target, String key) async {
  await tester.scrollUntilVisible(
    target,
    150,
    scrollable: find
        .descendant(of: find.byKey(Key(key)), matching: find.byType(Scrollable))
        .first,
  );
  await tester.pump();
}

Future<void> fill(WidgetTester tester, String identifier, String password) async {
  await tester.enterText(find.byType(TextField).at(0), identifier);
  await tester.enterText(find.byType(TextField).at(1), password);
}

Future<void> submit(WidgetTester tester) async {
  final button = find.widgetWithText(FilledButton, 'Iniciar sesión');
  await tester.ensureVisible(button);
  await tester.tap(button);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('M-01 pide los dos campos y valida el correo sin llamar al servidor', (tester) async {
    final repo = FakeRepository();
    await open(tester, repo);
    expect(find.text('Usuario o correo'), findsOneWidget);
    expect(find.text('Recordarme en este celular'), findsOneWidget);
    await submit(tester);
    expect(find.text(SessionTexts.missing), findsOneWidget);
    await fill(tester, 'carlos@correo', 'Clave-123');
    await submit(tester);
    expect(find.text(SessionTexts.emailFormat), findsOneWidget);
    expect(repo.calls, isEmpty);
  });

  testWidgets('entra, guarda el refresh token en el almacenamiento seguro y saluda', (tester) async {
    final repo = FakeRepository()..loginResult = ok;
    final storage = MemorySessionStorage();
    await open(tester, repo, storage);
    await fill(tester, ' carlos ', 'Uva-Isabella7');
    await tester.tap(find.text('Recordarme en este celular'));
    await submit(tester);
    expect(repo.calls, ['login:carlos:true']);
    expect(storage.token, 'r1');
    expect(find.text('Inicio de sesión realizado correctamente.'), findsOneWidget);
    expect(find.textContaining(', Carlos'), findsOneWidget);
    expect(find.text('Menú'), findsOneWidget);
  });

  testWidgets('M-01b muestra el detalle del prototipo y la pista de plataforma', (tester) async {
    final repo = FakeRepository()
      ..loginError = const SessionFailure(
        'invalid_credentials',
        'Usuario o contraseña incorrectos.',
        hint: 'Si usted es investigador o administrador, entre desde la página web.',
      );
    await open(tester, repo);
    await fill(tester, 'ana.rojas', 'Investiga2026!');
    await submit(tester);
    expect(find.text('Usuario o contraseña incorrectos.'), findsOneWidget);
    expect(find.text(SessionTexts.invalidDetail), findsOneWidget);
    expect(find.text('Si usted es investigador o administrador, entre desde la página web.'), findsOneWidget);
  });

  testWidgets('M-01c bloqueo con la hora y el botón para crear una contraseña nueva', (tester) async {
    final retryAt = DateTime(2026, 12, 10, 9, 47);
    final repo = FakeRepository()
      ..loginError = SessionFailure(
        'login_locked',
        'Demasiados intentos fallidos. Intente de nuevo en 15 minutos.',
        retryAt: retryAt,
      );
    await open(tester, repo);
    await fill(tester, 'carlos', 'Mala-clave1');
    await submit(tester);
    expect(find.text('Demasiados intentos fallidos. Intente de nuevo en 15 minutos.'), findsOneWidget);
    expect(find.text('Podrá intentar a las 9:47 a. m.'), findsOneWidget);
    expect(find.text(SessionTexts.lockedNext), findsOneWidget);
    expect(find.text('Crear una contraseña nueva'), findsOneWidget);
    expect(formatRetryTime(DateTime(2026, 1, 1, 0, 5)), '12:05 a. m.');
    expect(formatRetryTime(DateTime(2026, 1, 1, 13, 5)), '1:05 p. m.');
  });

  testWidgets('M-01d segundo paso: enviar, reenviar con espera, código incorrecto y entrar', (tester) async {
    final repo = FakeRepository()
      ..loginResult = const SecondStepRequired(
        challengeId: 'c1',
        defaultMethod: SecondStepMethod.email,
        options: [
          SecondStepOption(SecondStepMethod.email, 'car•••@correo.com'),
          SecondStepOption(SecondStepMethod.sms, '4567'),
          SecondStepOption(SecondStepMethod.totp, null),
        ],
      )
      ..verifyResults.addAll([
        const SessionFailure('code_invalid', 'El código de verificación no es válido.'),
        ok,
      ]);
    await open(tester, repo);
    await fill(tester, 'carlos', 'Uva-Isabella7');
    await submit(tester);
    expect(find.text('Confirme que es usted'), findsOneWidget);
    expect(find.text('Celular terminado en 4567'), findsOneWidget);
    expect(find.text('Google Authenticator u otra app gratuita'), findsOneWidget);

    await see(tester, find.text('Enviar código'), 'second-step-list');
    await tester.tap(find.text('Enviar código'));
    await tester.pump();
    expect(repo.calls.last, 'send:email');
    expect(find.textContaining('Le enviamos el código'), findsOneWidget);
    await see(tester, find.text('Reenviar código (30 s)'), 'second-step-list');
    await tester.pump(const Duration(seconds: 30));
    expect(find.text('Reenviar código'), findsOneWidget);

    await see(tester, find.text('Verificar y entrar'), 'second-step-list');
    final codeField = find.byType(TextField).last;
    await tester.enterText(codeField, '12a3');
    await tester.pump();
    expect(tester.widget<TextField>(codeField).controller!.text, '123');
    await tester.enterText(codeField, '000000');
    await tester.pump();
    await tester.ensureVisible(find.text('Verificar y entrar'));
    await tester.tap(find.text('Verificar y entrar'));
    await tester.pumpAndSettle();
    expect(find.text('El código de verificación no es válido.'), findsOneWidget);
    await tester.enterText(codeField, '482913');
    await tester.pump();
    await tester.ensureVisible(find.text('Verificar y entrar'));
    await tester.tap(find.text('Verificar y entrar'));
    await tester.pumpAndSettle();
    expect(repo.calls.last, 'verify:email:482913');
    expect(find.textContaining(', Carlos'), findsOneWidget);
  });

  testWidgets('con la app de códigos no hay botón de envío', (tester) async {
    final repo = FakeRepository()
      ..loginResult = const SecondStepRequired(
        challengeId: 'c2',
        defaultMethod: SecondStepMethod.totp,
        options: [SecondStepOption(SecondStepMethod.totp, null)],
      );
    await open(tester, repo);
    await fill(tester, 'carlos', 'Uva-Isabella7');
    await submit(tester);
    expect(find.text('Enviar código'), findsNothing);
  });

  testWidgets('HU_NTP_04: cerrar sesión desde el Menú borra el token y vuelve con el mensaje', (tester) async {
    final repo = FakeRepository();
    final storage = MemorySessionStorage()..token = 'r1';
    final session = await open(tester, repo, storage);
    expect(session.user, isNotNull);
    await tester.tap(find.text('Menú'));
    await tester.pumpAndSettle();
    expect(find.text('Carlos Ramírez'), findsOneWidget);
    expect(find.text('Agricultor'), findsOneWidget);
    await tester.tap(find.text('Cerrar sesión'));
    await tester.pumpAndSettle();
    expect(repo.calls.last, 'logout:r1');
    expect(storage.token, isNull);
    expect(find.text(SessionTexts.logoutOk), findsOneWidget);
    expect(session.accessToken, isNull);
  });

  testWidgets('HU_NTP_04: si el servidor falla, la sesión sigue y se muestra el error', (tester) async {
    final repo = FakeRepository()..logoutError = const SessionFailure('network', SessionTexts.logoutFailed);
    final storage = MemorySessionStorage()..token = 'r1';
    await open(tester, repo, storage);
    await tester.tap(find.text('Menú'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cerrar sesión'));
    await tester.pumpAndSettle();
    expect(find.text(SessionTexts.logoutFailed), findsOneWidget);
    expect(storage.token, 'r1');
  });

  test('al abrir la app: token rechazado se borra; sin conexión se conserva', () async {
    final storage = MemorySessionStorage()..token = 'viejo';
    final rejected = FakeRepository()..refreshError = const SessionFailure('invalid_refresh_token', 'x');
    await SessionController(rejected, storage).restore();
    expect(storage.token, isNull);
    storage.token = 'viejo';
    final offline = FakeRepository()..refreshError = const SessionFailure('network', 'x');
    final session = SessionController(offline, storage);
    await session.restore();
    expect(storage.token, 'viejo');
    expect(session.user, isNull);
    expect(session.restoring, isFalse);
  });

  group('HttpSessionRepository', () {
    test('manda client=app y entiende las dos respuestas', () async {
      final bodies = <Map<String, dynamic>>[];
      final repo = HttpSessionRepository(
        MockClient((request) async {
          bodies.add(jsonDecode(request.body) as Map<String, dynamic>);
          if (request.url.path.endsWith('/login')) {
            return http.Response(
              jsonEncode({
                'status': 'second_step_required',
                'challenge_id': 'c1',
                'default_method': 'email',
                'methods': [
                  {'method': 'email', 'destination': 'car•••@correo.com'},
                ],
                'expires_at': '2026-12-10T10:00:00Z',
              }),
              200,
              headers: {'content-type': 'application/json; charset=utf-8'},
            );
          }
          return http.Response(
            jsonEncode({
              'status': 'authenticated',
              'message': 'Inicio de sesión realizado correctamente.',
              'access_token': 'a',
              'refresh_token': 'r',
              'user': {'id': '1', 'full_name': 'Carlos', 'role': 'AGRICULTOR', 'username': 'carlos', 'email': null},
            }),
            200,
            headers: {'content-type': 'application/json; charset=utf-8'},
          );
        }),
        Uri.parse('http://gateway:18000'),
      );
      final step = await repo.login('carlos', 'x', true) as SecondStepRequired;
      expect(bodies.last, {'identifier': 'carlos', 'password': 'x', 'remember': true, 'client': 'app'});
      expect(step.options.single.destination, 'car•••@correo.com');
      final done = await repo.verify('c1', SecondStepMethod.email, '482913');
      expect(done.refreshToken, 'r');
      expect(bodies.last, {'challenge_id': 'c1', 'method': 'email', 'code': '482913'});
      await repo.refresh('r');
      expect(bodies.last, {'refresh_token': 'r'});
    });

    test('convierte los errores del servidor y la falta de conexión', () async {
      final locked = HttpSessionRepository(
        MockClient((_) async => http.Response(
          jsonEncode({'error': 'login_locked', 'message': 'Demasiados intentos fallidos. Intente de nuevo en 15 minutos.', 'retry_at': '2026-12-10T14:47:00Z'}),
          429,
        )),
        Uri.parse('http://gateway'),
      );
      await expectLater(
        locked.login('c', 'x', false),
        throwsA(isA<SessionFailure>().having((f) => f.retryAt, 'retryAt', DateTime.utc(2026, 12, 10, 14, 47))),
      );
      final down = HttpSessionRepository(MockClient((_) async => throw http.ClientException('sin red')), Uri.parse('http://gateway'));
      await expectLater(
        down.logout('r'),
        throwsA(isA<SessionFailure>().having((f) => f.message, 'message', SessionTexts.logoutFailed)),
      );
      await expectLater(
        down.login('c', 'x', false),
        throwsA(isA<SessionFailure>().having((f) => f.message, 'message', SessionTexts.unexpected)),
      );
    });
  });

  test('saludo e iniciales', () {
    expect(greeting(DateTime(2026, 1, 1, 7)), 'Buenos días');
    expect(greeting(DateTime(2026, 1, 1, 13)), 'Buenas tardes');
    expect(greeting(DateTime(2026, 1, 1, 21)), 'Buenas noches');
    expect(initials('Laura Méndez Ruiz'), 'LM');
  });
}

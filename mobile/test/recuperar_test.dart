import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/fincas/data/fincas_cache.dart';
import 'package:nutriplanta/features/recovery/recovery_repository.dart';
import 'package:nutriplanta/features/recovery/recuperar_page.dart';
import 'package:nutriplanta/features/session/data/session_storage.dart';
import 'package:nutriplanta/main.dart';

void phone(WidgetTester tester) {
  tester.view.physicalSize = const Size(1080, 2400);
  tester.view.devicePixelRatio = 2.75;
  addTearDown(tester.view.reset);
}

Finder campo() => find.descendant(of: find.byKey(const Key('recuperar-identificador')), matching: find.byType(TextField));

Future<void> tap(WidgetTester tester, Finder target) async {
  FocusManager.instance.primaryFocus?.unfocus();
  await tester.pumpAndSettle();
  await tester.ensureVisible(target);
  await tester.pumpAndSettle();
  await tester.tap(target);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('desde Iniciar sesión: valida el campo, pide el enlace y permite pedir otro (M-03, M-03b)', (tester) async {
    phone(tester);
    final pedidos = <Map<String, dynamic>>[];
    final client = MockClient((request) async {
      if (request.url.path == '/api/v1/auth/recuperar') {
        pedidos.add(jsonDecode(request.body) as Map<String, dynamic>);
        return http.Response(jsonEncode({'message': RecoveryTexts.sent}), 202,
            headers: {'content-type': 'application/json; charset=utf-8'});
      }
      return http.Response('{}', 401);
    });
    await tester.pumpWidget(NutriplantaApp(storage: MemorySessionStorage(), client: client, fincasCache: MemoryFincasCache()));
    await tester.pumpAndSettle();
    await tap(tester, find.text('¿Olvidó su contraseña?'));
    expect(find.text('Recuperar el acceso'), findsOneWidget);
    expect(find.text('Si no registró un correo'), findsOneWidget);
    expect(find.text('Ya tengo el código del administrador'), findsNothing);

    await tap(tester, find.byKey(const Key('recuperar-enviar')));
    expect(find.text(RecoveryTexts.missing), findsOneWidget);
    await tester.enterText(campo(), 'carlos@correo');
    await tap(tester, find.byKey(const Key('recuperar-enviar')));
    expect(find.text(RecoveryTexts.emailFormat), findsOneWidget);
    expect(pedidos, isEmpty);

    await tester.enterText(campo(), ' carlos.ramirez ');
    await tap(tester, find.byKey(const Key('recuperar-enviar')));
    expect(pedidos, [{'identificador': 'carlos.ramirez'}]);
    expect(find.text('Revise su correo'), findsOneWidget);
    expect(find.text(RecoveryTexts.sent), findsOneWidget);
    await tap(tester, find.byKey(const Key('enviado-otro')));
    expect(pedidos, hasLength(2));
    await tap(tester, find.byKey(const Key('enviado-volver')));
    expect(find.text('¿Olvidó su contraseña?'), findsOneWidget);
  });

  testWidgets('muestra el error del campo que devuelve el servidor y el error técnico', (tester) async {
    phone(tester);
    var status = 422;
    final repo = HttpRecoveryRepository(
      MockClient((_) async => status == 0
          ? throw http.ClientException('sin red')
          : http.Response(
              jsonEncode({'message': RecoveryTexts.emailFormat, 'fields': {'identificador': RecoveryTexts.emailFormat}}),
              status,
              headers: {'content-type': 'application/json; charset=utf-8'},
            )),
      Uri.parse('http://gateway'),
    );
    await tester.pumpWidget(MaterialApp(home: RecuperarPage(repository: repo)));
    await tester.enterText(campo(), 'carlos.ramirez');
    await tap(tester, find.byKey(const Key('recuperar-enviar')));
    expect(find.text(RecoveryTexts.emailFormat), findsOneWidget);
    status = 0;
    await tap(tester, find.byKey(const Key('recuperar-enviar')));
    expect(find.text(RecoveryTexts.failed), findsOneWidget);
  });
}

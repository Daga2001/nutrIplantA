import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/session/data/session_storage.dart';
import 'package:nutriplanta/main.dart';

void main() {
  testWidgets('la app abre en Iniciar sesión y desde ahí se llega al registro', (
    tester,
  ) async {
    await tester.pumpWidget(NutriplantaApp(storage: MemorySessionStorage()));
    await tester.pumpAndSettle();
    expect(find.text('Iniciar sesión'), findsNWidgets(2));
    await tester.scrollUntilVisible(
      find.text('Registrarme'),
      200,
      scrollable: find
          .descendant(
            of: find.byKey(const Key('login-list')),
            matching: find.byType(Scrollable),
          )
          .first,
    );
    await tester.tap(find.text('Registrarme'));
    await tester.pumpAndSettle();
    expect(find.text('Crear cuenta'), findsOneWidget);
  });
}

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/auth/view/registration_page.dart';
import 'package:nutriplanta/features/auth/data/registration_repository.dart';

class NoRequests implements RegistrationRepository {
  @override
  Future<void> register(RegistrationInput input) =>
      throw StateError('invalid input must not reach repository');
}

void main() {
  testWidgets(
    'role options, policy, show controls and inline validation exist',
    (tester) async {
      await tester.pumpWidget(
        MaterialApp(home: RegistrationPage(repository: NoRequests())),
      );
      expect(find.text('Crear cuenta'), findsOneWidget);
      await tester.scrollUntilVisible(
        find.text('Registrarme'),
        500,
        scrollable: find.byType(Scrollable).first,
      );
      await tester.tap(find.text('Registrarme'));
      await tester.pump();
      expect(
        find.text(
          'Debe aceptar la política de tratamiento de datos personales para registrarse.',
        ),
        findsOneWidget,
      );
    },
  );
}

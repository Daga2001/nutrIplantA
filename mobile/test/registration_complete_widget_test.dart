import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/auth/view/registration_page.dart';
import 'package:nutriplanta/features/auth/data/registration_repository.dart';

class RecordingPort implements RegistrationRepository {
  RegistrationInput? recorded;
  @override
  Future<void> register(RegistrationInput input) async {
    recorded = input;
  }
}

void main() {
  testWidgets(
    'valid UI fields and consent reach repository with Supervisor role',
    (tester) async {
      final port = RecordingPort();
      await tester.pumpWidget(
        MaterialApp(home: RegistrationPage(repository: port)),
      );
      Future<void> fill(String label, String value) async {
        await tester.scrollUntilVisible(
          find.text(label),
          300,
          scrollable: find.byType(Scrollable).first,
        );
        final column = find
            .ancestor(of: find.text(label), matching: find.byType(Column))
            .first;
        final field = find.descendant(
          of: column,
          matching: find.byType(TextField),
        );
        await tester.enterText(field, value);
        await tester.pump();
      }

      await fill('Nombre completo', 'Mobile UI Integration');
      await fill('Nombre de usuario', 'ui.supervisor');
      await fill('Contraseña', 'Uva-Isabella7');
      await fill('Confirmar contraseña', 'Uva-Isabella7');
      await tester.scrollUntilVisible(
        find.text('Supervisor'),
        300,
        scrollable: find.byType(Scrollable).first,
      );
      await tester.tap(find.text('Supervisor'));
      await tester.scrollUntilVisible(
        find.byType(Checkbox),
        300,
        scrollable: find.byType(Scrollable).first,
      );
      await tester.tap(find.byType(Checkbox));
      await tester.pump();
      await tester.scrollUntilVisible(
        find.text('Registrarme'),
        300,
        scrollable: find.byType(Scrollable).first,
      );
      await tester.tap(find.text('Registrarme'));
      await tester.pumpAndSettle();
      expect(port.recorded, isNotNull);
      expect(port.recorded!.confirmation, 'Uva-Isabella7');
      expect(port.recorded!.role, 'SUPERVISOR');
      expect(port.recorded!.accepted, isTrue);
      expect(port.recorded!.email, isEmpty);
    },
  );
}

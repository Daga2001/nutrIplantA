import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/auth/view/registration_page.dart';
import 'package:nutriplanta/features/auth/data/registration_repository.dart';
import 'package:nutriplanta/features/auth/view/registration_icons.dart';

class AvailabilityPort
    implements RegistrationRepository, UsernameAvailabilityRepository {
  int calls = 0;
  bool available = true;
  @override
  Future<void> register(RegistrationInput input) async {}
  @override
  Future<bool> checkUsernameAvailability(String username) async {
    calls++;
    return available;
  }
}

void main() {
  testWidgets(
    'registration binds current availability to the supplied rule and duplicate field error',
    (tester) async {
      tester.view.physicalSize = const Size(390, 2500);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      final port = AvailabilityPort();
      await tester.pumpWidget(
        MaterialApp(home: RegistrationPage(repository: port)),
      );
      final field = find.byType(TextField).at(1);
      await tester.enterText(field, 'available.user');
      await tester.pump(const Duration(milliseconds: 400));
      await tester.pump();
      expect(port.calls, 1);
      final rule = find
          .ancestor(
            of: find.text('Nadie más lo tiene'),
            matching: find.byType(Row),
          )
          .first;
      expect(
        find.descendant(
          of: rule,
          matching: find.byIcon(RegistrationIcons.checkCircle),
        ),
        findsOneWidget,
      );
      port.available = false;
      await tester.enterText(field, 'already.taken');
      await tester.pump(const Duration(milliseconds: 400));
      await tester.pump();
      expect(
        find.text(
          'Ese nombre de usuario ya lo tiene otra persona. Pruebe con otro, por ejemplo carlos.ramirez.',
        ),
        findsOneWidget,
      );
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );
}

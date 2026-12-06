import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/auth/data/registration_repository.dart';
import 'package:nutriplanta/features/auth/view/registration_page.dart';

class PendingRegistrationPort
    implements RegistrationRepository, UsernameAvailabilityRepository {
  final response = Completer<void>();
  @override
  Future<void> register(RegistrationInput input) => response.future;
  @override
  Future<bool> checkUsernameAvailability(String username) async => true;
}

void main() {
  testWidgets(
    'late POST conflict for an edited username does not mark the new candidate taken',
    (tester) async {
      // Keep all controls mounted; this test isolates the request/edit race, not scrolling.
      tester.view.physicalSize = const Size(390, 5000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      final port = PendingRegistrationPort();
      await tester.pumpWidget(
        MaterialApp(home: RegistrationPage(repository: port)),
      );
      final fields = find.byType(TextField);
      await tester.enterText(fields.at(0), 'Local fixture farmer');
      await tester.enterText(fields.at(1), 'first.user');
      await tester.enterText(fields.at(2), 'Uva-Isabella7');
      await tester.enterText(fields.at(3), 'Uva-Isabella7');
      await tester.tap(find.byType(Checkbox));
      await tester.pump(const Duration(milliseconds: 400));
      await tester.tap(find.text('Registrarme'));
      await tester.pump();
      await tester.enterText(fields.at(1), 'second.user');
      await tester.pump(const Duration(milliseconds: 400));
      const duplicate =
          'Ese nombre de usuario ya lo tiene otra persona. Pruebe con otro, por ejemplo carlos.ramirez.';
      port.response.completeError(
        const RegistrationFailure(duplicate, {'username': duplicate}),
      );
      await tester.pump();
      expect(find.text(duplicate), findsNothing);
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );
}

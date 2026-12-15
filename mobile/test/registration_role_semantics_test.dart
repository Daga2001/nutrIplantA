import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/auth/view/registration_page.dart';
import 'package:nutriplanta/features/auth/data/registration_repository.dart';

class NoRequests implements RegistrationRepository {
  @override
  Future<void> register(RegistrationInput input) async =>
      throw StateError('No request expected');
}

void main() {
  testWidgets(
    'mobile role choices expose radio checked state, not only visual selection',
    (tester) async {
      await tester.pumpWidget(
        MaterialApp(home: RegistrationPage(repository: NoRequests())),
      );
      await tester.scrollUntilVisible(
        find.text('Agricultor'),
        400,
        scrollable: find.byType(Scrollable).first,
      );
      Semantics choice(String title) => tester.widget<Semantics>(
        find
            .ancestor(
              of: find.text(title),
              matching: find.byWidgetPredicate(
                (widget) =>
                    widget is Semantics &&
                    widget.properties.inMutuallyExclusiveGroup == true,
              ),
            )
            .first,
      );
      expect(choice('Agricultor').properties.checked, isTrue);
      expect(choice('Supervisor').properties.checked, isFalse);
      await tester.ensureVisible(find.text('Supervisor'));
      await tester.tap(find.text('Supervisor'));
      await tester.pump();
      expect(choice('Agricultor').properties.checked, isFalse);
      expect(choice('Supervisor').properties.checked, isTrue);
    },
  );
}

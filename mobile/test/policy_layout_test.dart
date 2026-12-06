import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/auth/view/policy_page.dart';
import 'package:nutriplanta/features/auth/view/registration_icons.dart';

void main() {
  testWidgets(
    'M02c keeps approved policy sections inside the two supplied cards',
    (tester) async {
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      await tester.pumpWidget(const MaterialApp(home: PolicyPage()));
      await tester.pumpAndSettle();
      final firstHeading = find.text('Lo más importante, en pocas palabras');
      final card = find.ancestor(
        of: firstHeading,
        matching: find.byWidgetPredicate(
          (widget) =>
              widget is Container &&
              widget.decoration is BoxDecoration &&
              (widget.decoration! as BoxDecoration).color == Colors.white,
        ),
      );
      expect(card, findsOneWidget);
      expect(
        find.descendant(
          of: card,
          matching: find.byIcon(RegistrationIcons.checkCircle),
        ),
        findsNWidgets(7),
      );
      expect(
        tester.getTopLeft(
          find.text('Política de tratamiento de datos personales'),
        ),
        const Offset(20, 72),
      );
      await tester.scrollUntilVisible(
        find.text('La política completa tiene estas partes'),
        400,
        scrollable: find.byType(Scrollable).first,
      );
      final sections = find.ancestor(
        of: find.text('La política completa tiene estas partes'),
        matching: find.byWidgetPredicate(
          (widget) =>
              widget is Container &&
              widget.decoration is BoxDecoration &&
              (widget.decoration! as BoxDecoration).color == Colors.white,
        ),
      );
      expect(sections, findsOneWidget);
      expect(sections, isNot(card));
      expect(tester.takeException(), isNull);
    },
  );
}

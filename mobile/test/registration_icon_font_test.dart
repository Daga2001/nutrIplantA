import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/auth/view/registration_back_bar.dart';

void main() {
  testWidgets(
    'registration uses exact Material Symbols Rounded from the source export',
    (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(body: RegistrationBackBar(onPressed: () {})),
        ),
      );
      final icon = tester.widget<Icon>(find.byType(Icon).first);
      expect(icon.icon!.fontFamily, 'MaterialSymbolsRounded');
      expect(icon.weight, 500);
    },
  );
}

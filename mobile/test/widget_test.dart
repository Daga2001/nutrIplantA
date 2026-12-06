import 'package:flutter_test/flutter_test.dart';
import 'package:nutriplanta/main.dart';

void main() {
  testWidgets('app opens the real registration screen', (tester) async {
    await tester.pumpWidget(NutriplantaApp());
    expect(find.text('Crear cuenta'), findsOneWidget);
  });
}

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nutriplanta/features/auth/view/registration_page.dart';
import 'package:nutriplanta/features/session/data/session_storage.dart';
import 'package:nutriplanta/main.dart';

/// La app abre en Iniciar sesión; el registro se abre con «Registrarme».
Future<void> abrirRegistro(WidgetTester tester) async {
  await tester.pumpWidget(NutriplantaApp(storage: MemorySessionStorage()));
  await tester.pumpAndSettle();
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
}

void main() {
  testWidgets(
    'M02 distinguishes optional email text and uses the supplied role-card spacing',
    (tester) async {
      tester.view.physicalSize = const Size(390, 2500);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      await abrirRegistro(tester);
      final label = tester.widget<Text>(
        find.byWidgetPredicate(
          (widget) =>
              widget is Text &&
              widget.textSpan?.toPlainText() ==
                  'Correo electrónico (opcional, recomendado)',
        ),
      );
      final spans = (label.textSpan! as TextSpan).children!;
      expect(spans.last.style!.fontWeight, FontWeight.w400);
      expect(spans.last.style!.color, muted);
      final roleCard = tester.widget<Container>(
        find
            .ancestor(
              of: find.text('Agricultor'),
              matching: find.byType(Container),
            )
            .first,
      );
      expect(
        roleCard.padding,
        const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      );
    },
  );

  testWidgets('M02 uses the supplied 64px back bar and 8px body inset', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await abrirRegistro(tester);
    expect(tester.getTopLeft(find.text('Crear cuenta')), const Offset(20, 72));
    expect(tester.getSize(find.byType(TextField).first).height, 56);
    final paintedInput = InputDecorator.containerOf(
      tester.element(find.byType(EditableText).first),
    );
    expect(
      paintedInput!.size.height,
      56,
      reason: 'M02 visible input border, not just outer field constraints',
    );
    final label = tester.widget<Text>(find.text('Nombre completo'));
    expect(label.style!.height, 1.5);
  });
}

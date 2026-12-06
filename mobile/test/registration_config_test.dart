import 'package:flutter_test/flutter_test.dart';
import 'package:nutriplanta/main.dart';

void main() {
  test('default emulator registration uses gateway, including its limiter', () {
    final app = NutriplantaApp();
    addTearDown(app.repository.client.close);
    expect(app.repository.baseUrl.port, 18000);
  });
}

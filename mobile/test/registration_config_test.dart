import 'package:flutter_test/flutter_test.dart';
import 'package:nutriplanta/main.dart';

void main() {
  test('default emulator registration uses gateway, including its limiter', () {
    expect(apiBaseUrl.port, 18000);
  });
}

import 'package:flutter_test/flutter_test.dart';
import 'package:nutriplanta/features/auth/data/registration_repository.dart';

void main() {
  test('accented letters alone do not fulfill the special-character rule', () {
    const input = RegistrationInput(
      fullName: 'Carlos Ramírez',
      username: 'carlos',
      password: 'Abcdé123',
      confirmation: 'Abcdé123',
      accepted: true,
    );
    expect(
      input.validate()['password'],
      'La contraseña no cumple los requisitos mínimos de seguridad.',
    );
  });
}

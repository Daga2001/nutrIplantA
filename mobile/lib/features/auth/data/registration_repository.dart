import 'dart:convert';

import 'package:http/http.dart' as http;

class RegistrationInput {
  const RegistrationInput({
    required this.fullName,
    required this.username,
    required this.password,
    required this.confirmation,
    this.email = '',
    this.role = 'AGRICULTOR',
    this.accepted = false,
  });
  final String fullName, username, password, confirmation, email, role;
  final bool accepted;
  Map<String, String> validate() {
    final errors = <String, String>{};
    // Pydantic cuenta puntos de código, no unidades UTF-16.
    final fullNameLength = fullName.trim().runes.length;
    if (fullNameLength < 3 || fullNameLength > 100) {
      errors['full_name'] =
          'Escriba su nombre completo, entre 3 y 100 caracteres.';
    }
    if (!RegExp(r'^[A-Za-z0-9._]{4,20}$').hasMatch(username)) {
      errors['username'] = 'El nombre de usuario solo puede tener letras sin tilde, números, punto y guion bajo, sin espacios.';
    }
    if (passwordRules.any((rule) => !rule)) {
      errors['password'] =
          'La contraseña no cumple los requisitos mínimos de seguridad.';
    }
    if (password != confirmation || confirmation.isEmpty) {
      errors['confirm_password'] = 'Las contraseñas no coinciden.';
    }
    if (email.isNotEmpty &&
        (email.runes.length > 100 ||
            !RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]+$').hasMatch(email))) {
      errors['email'] =
          'El correo electrónico ingresado no tiene un formato válido.';
    }
    if (!accepted) errors['policy_accepted'] = 'Debe aceptar la política de tratamiento de datos personales para registrarse.';
    if (!['AGRICULTOR', 'SUPERVISOR'].contains(role)) {
      errors['role'] = 'Todos los campos obligatorios deben ser diligenciados.';
    }
    return errors;
  }

  List<bool> get passwordRules => [
    password.runes.length >= 8 && password.runes.length <= 64,
    RegExp('[A-Z]').hasMatch(password) && RegExp('[a-z]').hasMatch(password),
    RegExp('[0-9]').hasMatch(password),
    RegExp(r'[^\p{L}\p{N}\s]', unicode: true).hasMatch(password),
  ];
  Map<String, Object?> toJson() => {
    'full_name': fullName.trim(),
    'username': username,
    'password': password,
    'confirm_password': confirmation,
    'email': email.isEmpty ? null : email,
    'role': role,
    'policy_accepted': accepted,
  };
}

abstract interface class RegistrationRepository {
  Future<void> register(RegistrationInput input);
}

abstract interface class UsernameAvailabilityRepository {
  Future<bool> checkUsernameAvailability(String username);
}

class RegistrationFailure implements Exception {
  const RegistrationFailure(this.message, [this.fields = const {}]);
  final String message;
  final Map<String, String> fields;
}

class HttpRegistrationRepository
    implements RegistrationRepository, UsernameAvailabilityRepository {
  HttpRegistrationRepository(this.client, this.baseUrl);
  final http.Client client;
  final Uri baseUrl;
  @override
  Future<bool> checkUsernameAvailability(String username) async {
    final uri = baseUrl
        .resolve('/api/v1/auth/usernames/availability')
        .replace(queryParameters: {'username': username});
    final response = await client.get(uri).timeout(const Duration(seconds: 10));
    if (response.statusCode != 200) {
      throw const FormatException('Availability unknown');
    }
    final data = jsonDecode(response.body) as Map<String, dynamic>;
    if (data['username'] != username.toLowerCase() ||
        data['available'] is! bool) {
      throw const FormatException('Availability unknown');
    }
    return data['available'] as bool;
  }

  @override
  Future<void> register(RegistrationInput input) async {
    try {
      final response = await client
          .post(
            baseUrl.resolve('/api/v1/auth/register'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode(input.toJson()),
          )
          .timeout(const Duration(seconds: 30));
      if (response.statusCode == 201) return;
      final data = jsonDecode(response.body) as Map<String, dynamic>;
      throw RegistrationFailure(
        data['message'] as String? ??
            'No fue posible completar el registro. Intente nuevamente.',
        Map<String, String>.from(data['fields'] as Map? ?? {}),
      );
    } on RegistrationFailure {
      rethrow;
    } catch (_) {
      throw const RegistrationFailure(
        'No fue posible completar el registro. Intente nuevamente.',
      );
    }
  }
}

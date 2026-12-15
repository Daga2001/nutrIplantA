/// Modelos de la sesión de la app (HU_NTP_02 y HU_NTP_04).
library;

enum SecondStepMethod { email, sms, totp }

SecondStepMethod methodFromJson(String value) =>
    SecondStepMethod.values.firstWhere((m) => m.name == value);

class SessionUser {
  const SessionUser({
    required this.id,
    required this.fullName,
    required this.role,
    this.username,
    this.email,
  });

  factory SessionUser.fromJson(Map<String, dynamic> json) => SessionUser(
    id: json['id'] as String,
    fullName: json['full_name'] as String,
    role: json['role'] as String,
    username: json['username'] as String?,
    email: json['email'] as String?,
  );

  final String id, fullName, role;
  final String? username, email;

  Map<String, dynamic> toJson() => {
    'id': id,
    'full_name': fullName,
    'role': role,
    'username': username,
    'email': email,
  };

  String get firstName => fullName.trim().split(RegExp(r'\s+')).first;
  bool get isSupervisor => role == 'SUPERVISOR';
}

/// La contraseña fue correcta y la sesión quedó abierta.
class Authenticated {
  const Authenticated({
    required this.user,
    required this.accessToken,
    required this.refreshToken,
    required this.message,
  });

  factory Authenticated.fromJson(Map<String, dynamic> json) => Authenticated(
    user: SessionUser.fromJson(json['user'] as Map<String, dynamic>),
    accessToken: json['access_token'] as String,
    refreshToken: json['refresh_token'] as String,
    message: json['message'] as String? ?? '',
  );

  final SessionUser user;
  final String accessToken, refreshToken, message;
}

class SecondStepOption {
  const SecondStepOption(this.method, this.destination);
  final SecondStepMethod method;
  final String? destination;
}

/// La contraseña fue correcta pero falta el código de 6 números (A2).
class SecondStepRequired {
  const SecondStepRequired({
    required this.challengeId,
    required this.options,
    required this.defaultMethod,
  });

  factory SecondStepRequired.fromJson(Map<String, dynamic> json) =>
      SecondStepRequired(
        challengeId: json['challenge_id'] as String,
        options: [
          for (final item in json['methods'] as List<dynamic>)
            SecondStepOption(
              methodFromJson(
                (item as Map<String, dynamic>)['method'] as String,
              ),
              item['destination'] as String?,
            ),
        ],
        defaultMethod: methodFromJson(json['default_method'] as String),
      );

  final String challengeId;
  final List<SecondStepOption> options;
  final SecondStepMethod defaultMethod;
}

class CodeSent {
  const CodeSent(this.message, this.resendAfter);
  final String message;
  final int resendAfter;
}

/// Error con el texto que debe ver la persona y los datos para mostrarlo.
class SessionFailure implements Exception {
  const SessionFailure(
    this.code,
    this.message, {
    this.hint,
    this.note,
    this.retryAt,
    this.retryAfter,
  });

  final String code, message;
  final String? hint, note;
  final DateTime? retryAt;
  final int? retryAfter;

  @override
  String toString() => 'SessionFailure($code)';
}

abstract final class SessionTexts {
  static const missing = 'Debe ingresar el correo electrónico y la contraseña.';
  static const emailFormat =
      'El correo electrónico no tiene un formato válido.';
  static const unexpected =
      'No fue posible iniciar sesión. Intente nuevamente.';
  static const logoutOk = 'La sesión ha finalizado correctamente.';
  // Mismo texto del gateway cuando el token vence (no lo define el backlog).
  static const expired = 'Su sesión expiró. Inicie sesión nuevamente.';
  static const logoutFailed =
      'No fue posible cerrar la sesión. Intente nuevamente.';
  static const invalidDetail =
      'Revise que el usuario o el correo esté bien escrito. Puede tocar "Mostrar" para ver lo que escribió en la contraseña.';
  static const lockedNext =
      'Si no recuerda la contraseña, puede crear una nueva ahora mismo.';
}

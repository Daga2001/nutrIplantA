import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

/// Textos de HU_NTP_03 (backlog, numerales 2 a 6).
abstract final class RecoveryTexts {
  static const missing = 'Debe ingresar un correo electrónico.';
  static const emailFormat = 'El correo electrónico no tiene un formato válido.';
  static const sent = 'Si el correo electrónico se encuentra registrado, recibirá un enlace para restablecer su contraseña.';
  static const failed = 'No fue posible procesar la solicitud de recuperación. Intente nuevamente.';
}

class RecoveryFailure implements Exception {
  const RecoveryFailure(this.message, {this.field = false});

  final String message;

  /// true si el error es del campo «Usuario o correo».
  final bool field;
}

/// Revisa el campo antes de enviarlo (numeral 2.1 y A1).
String? checkIdentifier(String typed) {
  if (typed.isEmpty) return RecoveryTexts.missing;
  if (typed.contains('@') && (typed.length > 100 || !RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]+$').hasMatch(typed))) {
    return RecoveryTexts.emailFormat;
  }
  return null;
}

abstract interface class RecoveryRepository {
  /// Pide el enlace. Devuelve siempre el mismo mensaje, exista o no la cuenta.
  Future<String> requestLink(String identifier);
}

class HttpRecoveryRepository implements RecoveryRepository {
  HttpRecoveryRepository(this.client, this.baseUrl);

  final http.Client client;
  final Uri baseUrl;
  static const _timeout = Duration(seconds: 20);

  @override
  Future<String> requestLink(String identifier) async {
    http.Response response;
    try {
      response = await client
          .post(
            baseUrl.resolve('/api/v1/auth/recuperar'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({'identificador': identifier}),
          )
          .timeout(_timeout);
    } on Exception {
      throw const RecoveryFailure(RecoveryTexts.failed);
    }
    Map<String, dynamic> data;
    try {
      data = jsonDecode(utf8.decode(response.bodyBytes)) as Map<String, dynamic>;
    } on Object {
      data = const {};
    }
    if (response.statusCode >= 200 && response.statusCode < 300) {
      return data['message'] as String? ?? RecoveryTexts.sent;
    }
    final fields = data['fields'];
    if (fields is Map && fields['identificador'] is String) {
      throw RecoveryFailure(fields['identificador'] as String, field: true);
    }
    throw RecoveryFailure(
      response.statusCode >= 500 ? RecoveryTexts.failed : data['message'] as String? ?? RecoveryTexts.failed,
    );
  }
}

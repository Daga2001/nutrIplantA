import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import '../fincas/data/fincas_repository.dart' show AccessTokens;
import '../session/data/session_models.dart';

/// Textos de Mi perfil (HU_NTP_05): backlog y prototipo; los nuevos, anotados en el informe.
abstract final class PerfilTexts {
  static const ok = 'La información del perfil fue actualizada correctamente.';
  static const fallo = 'No fue posible actualizar la información del perfil. Intente nuevamente.';
  static const celularMal = 'Escriba un celular de 10 dígitos, por ejemplo 300 123 4567.';
  static const codigoFalta = 'Escriba los 6 números del mensaje de texto.';
  static const appCodigoFalta = 'Escriba los 6 números que muestra la app.';
}

class Seguridad {
  const Seguridad({
    required this.dosPasos,
    required this.siempreActiva,
    required this.correo,
    required this.celular,
    required this.appCodigos,
    this.message,
  });

  factory Seguridad.fromJson(Map<String, dynamic> json) => Seguridad(
    dosPasos: json['dos_pasos'] as bool,
    siempreActiva: json['siempre_activa'] as bool,
    correo: json['correo'] as bool,
    celular: json['celular'] as String?,
    appCodigos: json['app_codigos'] as bool,
    message: json['message'] as String?,
  );

  final bool dosPasos, siempreActiva, correo, appCodigos;
  final String? celular, message;
}

class AppCodigos {
  const AppCodigos(this.clave, this.uri, this.qrPng);

  final String clave, uri;
  final List<int> qrPng;
}

class PerfilFailure implements Exception {
  const PerfilFailure(this.message, {this.field, this.retryAfter});

  final String message;
  final String? field;
  final int? retryAfter;
}

abstract interface class SecurityRepository {
  Future<Seguridad> estado();
  Future<Seguridad> dosPasos(bool activo);
  Future<(String, int)> enviarCodigo(String celular);
  Future<Seguridad> verificarCelular(String celular, String codigo);
  Future<AppCodigos> iniciarApp();
  Future<Seguridad> activarApp(String codigo);
}

class HttpSecurityRepository implements SecurityRepository {
  HttpSecurityRepository(this.client, this.baseUrl, this.tokens);

  final http.Client client;
  final Uri baseUrl;
  final AccessTokens tokens;
  static const _timeout = Duration(seconds: 20);

  Future<http.Response> _once(String method, String path, Object? body, String token) {
    final request = http.Request(method, baseUrl.resolve(path))
      ..headers['Authorization'] = 'Bearer $token'
      ..headers['Content-Type'] = 'application/json';
    if (body != null) request.body = jsonEncode(body);
    return client.send(request).then(http.Response.fromStream).timeout(_timeout);
  }

  Future<Map<String, dynamic>> _send(String method, String path, [Object? body]) async {
    http.Response response;
    try {
      final token = tokens.accessToken ?? await tokens.renewAccess() ?? '';
      response = await _once(method, path, body, token);
      if (response.statusCode == 401) {
        response = await _once(method, path, body, await tokens.renewAccess() ?? '');
      }
    } on SessionFailure {
      throw const PerfilFailure(PerfilTexts.fallo);
    } on Exception {
      throw const PerfilFailure(PerfilTexts.fallo);
    }
    Map<String, dynamic> data;
    try {
      data = jsonDecode(utf8.decode(response.bodyBytes)) as Map<String, dynamic>;
    } on Object {
      data = const {};
    }
    if (response.statusCode >= 200 && response.statusCode < 300) return data;
    throw PerfilFailure(
      response.statusCode >= 500 ? PerfilTexts.fallo : data['message'] as String? ?? PerfilTexts.fallo,
      field: data['field'] as String?,
      retryAfter: (data['retry_after'] as num?)?.toInt(),
    );
  }

  @override
  Future<Seguridad> estado() async => Seguridad.fromJson(await _send('GET', '/api/v1/auth/me/seguridad'));

  @override
  Future<Seguridad> dosPasos(bool activo) async =>
      Seguridad.fromJson(await _send('PUT', '/api/v1/auth/me/seguridad/dos-pasos', {'activo': activo}));

  @override
  Future<(String, int)> enviarCodigo(String celular) async {
    final data = await _send('POST', '/api/v1/auth/me/celular/codigo', {'celular': celular});
    return (data['message'] as String, (data['reenviar_en'] as num).toInt());
  }

  @override
  Future<Seguridad> verificarCelular(String celular, String codigo) async => Seguridad.fromJson(
    await _send('POST', '/api/v1/auth/me/celular/verificar', {'celular': celular, 'codigo': codigo}),
  );

  @override
  Future<AppCodigos> iniciarApp() async {
    final data = await _send('POST', '/api/v1/auth/me/app-codigos');
    final qr = data['qr'] as String;
    return AppCodigos(
      data['clave'] as String,
      data['uri'] as String,
      base64Decode(qr.substring(qr.indexOf(',') + 1)),
    );
  }

  @override
  Future<Seguridad> activarApp(String codigo) async =>
      Seguridad.fromJson(await _send('POST', '/api/v1/auth/me/app-codigos/activar', {'codigo': codigo}));
}

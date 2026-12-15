import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import '../../session/data/session_models.dart';
import 'fincas_models.dart';

/// De dónde sale el token de acceso. Lo implementa SessionController.
abstract interface class AccessTokens {
  String? get accessToken;

  /// Renueva el token con el refresh token guardado. Lanza SessionFailure si no puede.
  Future<String?> renewAccess();
}

abstract interface class FincasRepository {
  Future<List<Finca>> misFincas();
  Future<Finca> detalle(String fincaId);
  Future<Guardado<Finca>> registrar(FincaDatos datos);
  Future<Guardado<Finca>> actualizar(String fincaId, FincaDatos datos);
  Future<String> eliminar(String fincaId);
  Future<Catalogo> catalogo();
  Future<List<Cultivo>> cultivos(String fincaId);
  Future<Guardado<Cultivo>> registrarCultivo(CultivoDatos datos);
  Future<Guardado<Cultivo>> actualizarCultivo(
    String cultivoId,
    CultivoDatos datos,
  );
  Future<String> eliminarCultivo(String cultivoId);
}

/// Habla con el gateway (que envía estas rutas al diagnostico-service).
class HttpFincasRepository implements FincasRepository {
  HttpFincasRepository(this.client, this.baseUrl, this.tokens);

  final http.Client client;
  final Uri baseUrl;
  final AccessTokens tokens;
  static const _timeout = Duration(seconds: 20);

  Future<http.Response> _once(
    String method,
    String path,
    Object? body,
    String token,
  ) {
    final request = http.Request(method, baseUrl.resolve(path))
      ..headers['Authorization'] = 'Bearer $token'
      ..headers['Accept'] = 'application/json';
    if (body != null) {
      request.headers['Content-Type'] = 'application/json';
      request.body = jsonEncode(body);
    }
    return client
        .send(request)
        .then(http.Response.fromStream)
        .timeout(_timeout);
  }

  Future<String> _renew(String fallback) async {
    try {
      final token = await tokens.renewAccess();
      if (token == null) {
        throw const FincasFailure(FincasTexts.sesionVencida, status: 401);
      }
      return token;
    } on SessionFailure catch (failure) {
      if (failure.code == 'network') {
        throw FincasFailure(fallback, offline: true);
      }
      throw const FincasFailure(FincasTexts.sesionVencida, status: 401);
    }
  }

  Future<dynamic> _send(
    String method,
    String path, {
    Object? body,
    required String fallback,
  }) async {
    http.Response response;
    try {
      final token = tokens.accessToken ?? await _renew(fallback);
      response = await _once(method, path, body, token);
      if (response.statusCode == 401) {
        response = await _once(method, path, body, await _renew(fallback));
      }
    } on FincasFailure {
      rethrow;
    } on Exception {
      throw FincasFailure(fallback, offline: true);
    }
    Object? data;
    try {
      data = jsonDecode(utf8.decode(response.bodyBytes));
    } on Object {
      data = null;
    }
    if (response.statusCode >= 200 && response.statusCode < 300) return data;
    final error = data is Map<String, dynamic>
        ? data
        : const <String, dynamic>{};
    // Un 500 o una respuesta sin texto muestran el mensaje de error técnico de la acción.
    final message = response.statusCode >= 500
        ? null
        : error['message'] as String?;
    throw FincasFailure(
      message ?? fallback,
      field: error['field'] as String?,
      status: response.statusCode,
    );
  }

  Map<String, dynamic> _map(Object? data) => data as Map<String, dynamic>;

  @override
  Future<List<Finca>> misFincas() async {
    final data = _map(
      await _send(
        'GET',
        '/api/v1/fincas',
        fallback: FincasTexts.fallaConsultarFincas,
      ),
    );
    return [
      for (final item in data['items'] as List)
        Finca.fromJson(item as Map<String, dynamic>),
    ];
  }

  @override
  Future<Finca> detalle(String fincaId) async => Finca.fromJson(
    _map(
      await _send(
        'GET',
        '/api/v1/fincas/$fincaId',
        fallback: FincasTexts.fallaConsultarFincas,
      ),
    ),
  );

  Guardado<Finca> _fincaGuardada(Object? data) {
    final map = _map(data);
    return Guardado(
      map['message'] as String,
      Finca.fromJson(map['finca'] as Map<String, dynamic>),
    );
  }

  @override
  Future<Guardado<Finca>> registrar(FincaDatos datos) async => _fincaGuardada(
    await _send(
      'POST',
      '/api/v1/fincas',
      body: datos.toJson(),
      fallback: FincasTexts.fallaRegistrarFinca,
    ),
  );

  @override
  Future<Guardado<Finca>> actualizar(String fincaId, FincaDatos datos) async =>
      _fincaGuardada(
        await _send(
          'PUT',
          '/api/v1/fincas/$fincaId',
          body: datos.toJson(),
          fallback: FincasTexts.fallaActualizarFinca,
        ),
      );

  @override
  Future<String> eliminar(String fincaId) async =>
      _map(
            await _send(
              'DELETE',
              '/api/v1/fincas/$fincaId',
              fallback: FincasTexts.fallaEliminarFinca,
            ),
          )['message']
          as String;

  @override
  Future<Catalogo> catalogo() async => Catalogo.fromJson(
    _map(
      await _send(
        'GET',
        '/api/v1/catalogos',
        fallback: FincasTexts.fallaConsultarCultivos,
      ),
    ),
  );

  @override
  Future<List<Cultivo>> cultivos(String fincaId) async {
    final data = _map(
      await _send(
        'GET',
        '/api/v1/fincas/$fincaId/cultivos',
        fallback: FincasTexts.fallaConsultarCultivos,
      ),
    );
    return [
      for (final item in data['items'] as List)
        Cultivo.fromJson(item as Map<String, dynamic>),
    ];
  }

  Guardado<Cultivo> _cultivoGuardado(Object? data) {
    final map = _map(data);
    return Guardado(
      map['message'] as String,
      Cultivo.fromJson(map['cultivo'] as Map<String, dynamic>),
    );
  }

  @override
  Future<Guardado<Cultivo>> registrarCultivo(CultivoDatos datos) async =>
      _cultivoGuardado(
        await _send(
          'POST',
          '/api/v1/cultivos',
          body: datos.toJson(),
          fallback: FincasTexts.fallaRegistrarCultivo,
        ),
      );

  @override
  Future<Guardado<Cultivo>> actualizarCultivo(
    String cultivoId,
    CultivoDatos datos,
  ) async => _cultivoGuardado(
    await _send(
      'PUT',
      '/api/v1/cultivos/$cultivoId',
      body: datos.toJson(),
      fallback: FincasTexts.fallaActualizarCultivo,
    ),
  );

  @override
  Future<String> eliminarCultivo(String cultivoId) async =>
      _map(
            await _send(
              'DELETE',
              '/api/v1/cultivos/$cultivoId',
              fallback: FincasTexts.fallaEliminarCultivo,
            ),
          )['message']
          as String;
}

import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import 'session_models.dart';

abstract interface class SessionRepository {
  Future<Object> login(String identifier, String password, bool remember);
  Future<CodeSent> sendCode(String challengeId, SecondStepMethod method);
  Future<Authenticated> verify(
    String challengeId,
    SecondStepMethod method,
    String code,
  );
  Future<Authenticated> refresh(String refreshToken);
  Future<String> logout(String refreshToken);
}

/// Habla con el gateway. La app se identifica con client = "app" (A4).
class HttpSessionRepository implements SessionRepository {
  HttpSessionRepository(this.client, this.baseUrl);

  final http.Client client;
  final Uri baseUrl;
  static const _timeout = Duration(seconds: 20);

  Future<Map<String, dynamic>> _post(
    String path,
    Map<String, Object?> body, {
    String fallback = SessionTexts.unexpected,
  }) async {
    http.Response response;
    try {
      response = await client
          .post(
            baseUrl.resolve(path),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode(body),
          )
          .timeout(_timeout);
    } on Exception {
      throw SessionFailure('network', fallback);
    }
    Map<String, dynamic> data;
    try {
      data = jsonDecode(utf8.decode(response.bodyBytes)) as Map<String, dynamic>;
    } on Object {
      data = const {};
    }
    if (response.statusCode >= 200 && response.statusCode < 300) return data;
    throw SessionFailure(
      data['error'] as String? ?? 'unexpected',
      data['message'] as String? ?? fallback,
      hint: data['hint'] as String?,
      note: data['note'] as String?,
      retryAt: data['retry_at'] == null
          ? null
          : DateTime.tryParse(data['retry_at'] as String),
      retryAfter: (data['retry_after'] as num?)?.toInt(),
    );
  }

  @override
  Future<Object> login(String identifier, String password, bool remember) async {
    final data = await _post('/api/v1/auth/login', {
      'identifier': identifier,
      'password': password,
      'remember': remember,
      'client': 'app',
    });
    return data['status'] == 'second_step_required'
        ? SecondStepRequired.fromJson(data)
        : Authenticated.fromJson(data);
  }

  @override
  Future<CodeSent> sendCode(String challengeId, SecondStepMethod method) async {
    final data = await _post('/api/v1/auth/login/second-step/code', {
      'challenge_id': challengeId,
      'method': method.name,
    });
    return CodeSent(
      data['message'] as String,
      (data['resend_after'] as num?)?.toInt() ?? 30,
    );
  }

  @override
  Future<Authenticated> verify(
    String challengeId,
    SecondStepMethod method,
    String code,
  ) async => Authenticated.fromJson(
    await _post('/api/v1/auth/login/second-step/verify', {
      'challenge_id': challengeId,
      'method': method.name,
      'code': code,
    }),
  );

  @override
  Future<Authenticated> refresh(String refreshToken) async =>
      Authenticated.fromJson(
        await _post('/api/v1/auth/refresh', {'refresh_token': refreshToken}),
      );

  @override
  Future<String> logout(String refreshToken) async {
    final data = await _post('/api/v1/auth/logout', {
      'refresh_token': refreshToken,
    }, fallback: SessionTexts.logoutFailed);
    return data['message'] as String? ?? SessionTexts.logoutOk;
  }
}

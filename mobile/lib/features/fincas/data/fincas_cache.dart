import 'dart:convert';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Copia de fincas, cultivos y listas en el teléfono para verlas sin señal
/// (DAS 4.5). Se borra al cerrar sesión (políticas de datos v1.0).
abstract interface class FincasCache {
  Future<Map<String, dynamic>?> read();
  Future<void> write(Map<String, dynamic> data);
  Future<void> clear();
}

/// Usa el almacenamiento cifrado del teléfono, igual que el refresh token.
class SecureFincasCache implements FincasCache {
  SecureFincasCache([FlutterSecureStorage? storage])
    : _storage = storage ?? const FlutterSecureStorage();

  static const _key = 'nutriplanta.copia.fincas';
  final FlutterSecureStorage _storage;

  @override
  Future<Map<String, dynamic>?> read() async {
    final raw = await _storage.read(key: _key);
    if (raw == null) return null;
    try {
      return jsonDecode(raw) as Map<String, dynamic>;
    } on Object {
      return null;
    }
  }

  @override
  Future<void> write(Map<String, dynamic> data) =>
      _storage.write(key: _key, value: jsonEncode(data));

  @override
  Future<void> clear() => _storage.delete(key: _key);
}

/// Para pruebas: no toca el teléfono.
class MemoryFincasCache implements FincasCache {
  Map<String, dynamic>? data;

  @override
  Future<Map<String, dynamic>?> read() async => data == null
      ? null
      : jsonDecode(jsonEncode(data)) as Map<String, dynamic>;

  @override
  Future<void> write(Map<String, dynamic> value) async =>
      data = jsonDecode(jsonEncode(value)) as Map<String, dynamic>;

  @override
  Future<void> clear() async => data = null;
}

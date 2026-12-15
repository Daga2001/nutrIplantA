import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Dónde guarda la app el refresh token (HU_NTP_02 T3): el almacenamiento
/// seguro del teléfono. El access token solo vive en memoria.
abstract interface class SessionStorage {
  Future<String?> readRefreshToken();
  Future<void> writeRefreshToken(String token);

  /// Nombre y rol de quien inició sesión, para abrir la app sin señal (DAS 4.5).
  Future<String?> readUser();
  Future<void> writeUser(String json);
  Future<void> clear();
}

class SecureSessionStorage implements SessionStorage {
  SecureSessionStorage([FlutterSecureStorage? storage])
    : _storage = storage ?? const FlutterSecureStorage();

  static const _key = 'nutriplanta.refresh_token';
  static const _userKey = 'nutriplanta.usuario';
  final FlutterSecureStorage _storage;

  @override
  Future<String?> readRefreshToken() => _storage.read(key: _key);

  @override
  Future<void> writeRefreshToken(String token) =>
      _storage.write(key: _key, value: token);

  @override
  Future<String?> readUser() => _storage.read(key: _userKey);

  @override
  Future<void> writeUser(String json) =>
      _storage.write(key: _userKey, value: json);

  @override
  Future<void> clear() async {
    await _storage.delete(key: _key);
    await _storage.delete(key: _userKey);
  }
}

/// Para pruebas: no toca el teléfono.
class MemorySessionStorage implements SessionStorage {
  String? token;
  String? user;

  @override
  Future<String?> readRefreshToken() async => token;

  @override
  Future<void> writeRefreshToken(String value) async => token = value;

  @override
  Future<String?> readUser() async => user;

  @override
  Future<void> writeUser(String json) async => user = json;

  @override
  Future<void> clear() async {
    token = null;
    user = null;
  }
}

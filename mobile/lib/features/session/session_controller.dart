import 'dart:convert';

import 'package:flutter/foundation.dart';

import '../fincas/data/fincas_repository.dart';
import 'data/session_models.dart';
import 'data/session_repository.dart';
import 'data/session_storage.dart';

/// Estado de la sesión de la app. Avisa a la interfaz cuando se abre o se cierra.
class SessionController extends ChangeNotifier implements AccessTokens {
  SessionController(this.repository, this.storage, {this.clearLocalData});

  final SessionRepository repository;
  final SessionStorage storage;

  /// Borra las copias guardadas en el teléfono (fincas, cultivos) al cerrar sesión.
  final Future<void> Function()? clearLocalData;

  SessionUser? user;
  String? _accessToken;
  String? _refreshToken;
  Future<String?>? _renewing;
  bool restoring = true;

  /// La app se abrió sin señal con la sesión guardada: se ven las copias del teléfono.
  bool offline = false;

  /// Mensaje para la pantalla de inicio de sesión (por ejemplo, al cerrar sesión).
  String? farewell;

  /// Mensaje de bienvenida para la pantalla de Inicio (numeral 5).
  String? welcome;

  @override
  String? get accessToken => _accessToken;

  /// Al abrir la app: si hay un refresh token guardado, se renueva la sesión.
  Future<void> restore() async {
    try {
      final saved = await storage.readRefreshToken();
      if (saved != null) {
        try {
          await _open(await repository.refresh(saved), greet: false);
        } on SessionFailure catch (failure) {
          if (failure.code != 'network') {
            // El servidor rechazó el token: se borra todo lo guardado.
            await _forget();
          } else {
            // Sin conexión se conserva el token para intentar después y, si se
            // sabe quién es, se abre con las copias guardadas en el teléfono.
            final json = await storage.readUser();
            if (json != null) {
              user = SessionUser.fromJson(
                jsonDecode(json) as Map<String, dynamic>,
              );
              _refreshToken = saved;
              offline = true;
            }
          }
        }
      }
    } finally {
      restoring = false;
      notifyListeners();
    }
  }

  Future<void> complete(Authenticated result) => _open(result, greet: true);

  Future<void> _open(Authenticated result, {required bool greet}) async {
    await storage.writeRefreshToken(result.refreshToken);
    await storage.writeUser(jsonEncode(result.user.toJson()));
    user = result.user;
    _accessToken = result.accessToken;
    _refreshToken = result.refreshToken;
    offline = false;
    welcome = greet ? result.message : null;
    farewell = null;
    notifyListeners();
  }

  /// Renueva el token de acceso sin cambiar de pantalla. Si dos pantallas lo
  /// piden a la vez, se hace una sola renovación. Si el servidor rechaza el
  /// refresh token, la sesión se cierra en el teléfono.
  @override
  Future<String?> renewAccess() =>
      _renewing ??= _renew().whenComplete(() => _renewing = null);

  Future<String?> _renew() async {
    final token = _refreshToken;
    if (token == null) return null;
    try {
      final result = await repository.refresh(token);
      await storage.writeRefreshToken(result.refreshToken);
      _accessToken = result.accessToken;
      _refreshToken = result.refreshToken;
      offline = false;
      return _accessToken;
    } on SessionFailure catch (failure) {
      if (failure.code != 'network') {
        await _forget();
        farewell = SessionTexts.expired;
        notifyListeners();
      }
      rethrow;
    }
  }

  Future<void> _forget() async {
    await storage.clear();
    try {
      await clearLocalData?.call();
    } on Object catch (error) {
      // Cerrar sesión no se detiene por esto; la copia es de esta persona y
      // nadie más la puede ver (FincasStore revisa de quién es).
      debugPrint('No se pudo borrar la copia local: $error');
    }
    user = null;
    _accessToken = null;
    _refreshToken = null;
    offline = false;
    welcome = null;
  }

  /// HU_NTP_04: revoca la sesión en el servidor y borra los tokens del teléfono.
  /// Si el servidor no responde, lanza SessionFailure y la sesión sigue abierta.
  Future<void> logout() async {
    final token = _refreshToken;
    final message = token == null
        ? SessionTexts.logoutOk
        : await repository.logout(token);
    await _forget();
    farewell = message;
    notifyListeners();
  }
}

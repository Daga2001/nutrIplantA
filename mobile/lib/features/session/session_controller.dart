import 'package:flutter/foundation.dart';

import 'data/session_models.dart';
import 'data/session_repository.dart';
import 'data/session_storage.dart';

/// Estado de la sesión de la app. Avisa a la interfaz cuando se abre o se cierra.
class SessionController extends ChangeNotifier {
  SessionController(this.repository, this.storage);

  final SessionRepository repository;
  final SessionStorage storage;

  SessionUser? user;
  String? _accessToken;
  String? _refreshToken;
  bool restoring = true;

  /// Mensaje para la pantalla de inicio de sesión (por ejemplo, al cerrar sesión).
  String? farewell;

  /// Mensaje de bienvenida para la pantalla de Inicio (numeral 5).
  String? welcome;

  String? get accessToken => _accessToken;

  /// Al abrir la app: si hay un refresh token guardado, se renueva la sesión.
  Future<void> restore() async {
    try {
      final saved = await storage.readRefreshToken();
      if (saved != null) {
        try {
          await _open(await repository.refresh(saved), greet: false);
        } on SessionFailure catch (failure) {
          // Sin conexión se conserva el token para intentar después; si el
          // servidor lo rechazó, se borra.
          if (failure.code != 'network') await storage.clear();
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
    user = result.user;
    _accessToken = result.accessToken;
    _refreshToken = result.refreshToken;
    welcome = greet ? result.message : null;
    farewell = null;
    notifyListeners();
  }

  /// HU_NTP_04: revoca la sesión en el servidor y borra los tokens del teléfono.
  /// Si el servidor no responde, lanza SessionFailure y la sesión sigue abierta.
  Future<void> logout() async {
    final token = _refreshToken;
    final message = token == null
        ? SessionTexts.logoutOk
        : await repository.logout(token);
    await storage.clear();
    user = null;
    _accessToken = null;
    _refreshToken = null;
    welcome = null;
    farewell = message;
    notifyListeners();
  }
}

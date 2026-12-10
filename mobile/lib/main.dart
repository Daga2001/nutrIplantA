import 'package:material_ui/material_ui.dart';
import 'package:http/http.dart' as http;
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

import 'features/auth/data/registration_repository.dart';
import 'features/auth/view/registration_page.dart';
import 'features/fincas/data/fincas_cache.dart';
import 'features/fincas/data/fincas_repository.dart';
import 'features/fincas/data/fincas_store.dart';
import 'features/fincas/view/mis_fincas_view.dart';
import 'features/home/home_shell.dart';
import 'features/profile/mi_perfil_page.dart';
import 'features/profile/security_repository.dart';
import 'features/recovery/recovery_repository.dart';
import 'features/recovery/recuperar_page.dart';
import 'features/session/data/session_repository.dart';
import 'features/session/data/session_storage.dart';
import 'features/session/session_controller.dart';
import 'features/session/view/login_page.dart';
import 'ui/np.dart';

void main() {
  LicenseRegistry.addLicense(() async* {
    for (final entry in {
      'Atkinson Hyperlegible Next': 'assets/OFL.txt',
      'Material Symbols Rounded': 'assets/MaterialSymbols-LICENSE',
    }.entries) {
      yield LicenseEntryWithLineBreaks([
        entry.key,
      ], await rootBundle.loadString(entry.value));
    }
  });
  runApp(NutriplantaApp());
}

final apiBaseUrl = Uri.parse(
  const String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:18000',
  ),
);

class NutriplantaApp extends StatefulWidget {
  NutriplantaApp({
    super.key,
    SessionStorage? storage,
    http.Client? client,
    FincasCache? fincasCache,
  }) : storage = storage ?? SecureSessionStorage(),
       client = client ?? http.Client(),
       fincasCache = fincasCache ?? SecureFincasCache();

  final SessionStorage storage;
  final http.Client client;

  /// Copia de fincas y cultivos para verlos sin señal; se borra al cerrar sesión.
  final FincasCache fincasCache;

  @override
  State<NutriplantaApp> createState() => _NutriplantaAppState();
}

class _NutriplantaAppState extends State<NutriplantaApp> {
  late final registration = HttpRegistrationRepository(
    widget.client,
    apiBaseUrl,
  );
  late final session = SessionController(
    HttpSessionRepository(widget.client, apiBaseUrl),
    widget.storage,
    clearLocalData: widget.fincasCache.clear,
  );
  late final fincas = HttpFincasRepository(widget.client, apiBaseUrl, session);
  late final seguridad = HttpSecurityRepository(widget.client, apiBaseUrl, session);
  late final recuperacion = HttpRecoveryRepository(widget.client, apiBaseUrl);
  final navigator = GlobalKey<NavigatorState>();

  @override
  void initState() {
    super.initState();
    session.addListener(_onSession);
    session.restore();
  }

  void _onSession() {
    // Al abrir o cerrar la sesión se vuelve a la primera pantalla.
    navigator.currentState?.popUntil((route) => route.isFirst);
    setState(() {});
  }

  @override
  void dispose() {
    session.removeListener(_onSession);
    session.dispose();
    super.dispose();
  }

  Widget _home(BuildContext context) {
    if (session.restoring) {
      return const Scaffold(
        backgroundColor: paper,
        body: Center(child: CircularProgressIndicator(color: leaf)),
      );
    }
    if (session.user != null) {
      return HomeShell(
        session: session,
        // M-20 y M-20s Mi perfil (parte de seguridad, HU_NTP_05).
        onOpenProfile: (context) => Navigator.of(context).push(
          MaterialPageRoute<void>(
            builder: (_) => MiPerfilPage(repository: seguridad, user: session.user!),
          ),
        ),
        extraTabs: [
          // M-08 Mis fincas: pestaña «Fincas» del supervisor (NavM).
          HomeTab(
            label: 'Fincas',
            icon: NpIcons.agriculture,
            roles: const {'SUPERVISOR'},
            builder: (_) => MisFincasView(
              store: FincasStore(fincas, widget.fincasCache, session.user!.id),
            ),
          ),
        ],
      );
    }
    return LoginPage(
      session: session,
      onRegister: () => Navigator.of(context).push(
        MaterialPageRoute<void>(
          builder: (context) => RegistrationPage(
            repository: registration,
            onReturnToLogin: () => Navigator.of(context).pop(),
          ),
        ),
      ),
      // HU_NTP_03 (M-03) y A6: también desde el bloqueo por intentos fallidos.
      onForgotPassword: () => Navigator.of(context).push(
        MaterialPageRoute<void>(builder: (_) => RecuperarPage(repository: recuperacion)),
      ),
    );
  }

  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'NutrI-PlantA',
    navigatorKey: navigator,
    debugShowCheckedModeBanner: false,
    theme: ThemeData(
      useMaterial3: true,
      fontFamily: 'Atkinson',
      scaffoldBackgroundColor: paper,
      colorScheme: ColorScheme.fromSeed(seedColor: leaf),
      textTheme: const TextTheme(
        bodyMedium: TextStyle(color: ink, fontSize: 18),
      ),
    ),
    home: Builder(builder: _home),
  );
}

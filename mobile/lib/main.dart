import 'package:material_ui/material_ui.dart';
import 'package:http/http.dart' as http;
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

import 'features/auth/data/registration_repository.dart';
import 'features/auth/view/registration_page.dart';
import 'features/home/home_shell.dart';
import 'features/session/data/session_repository.dart';
import 'features/session/data/session_storage.dart';
import 'features/session/session_controller.dart';
import 'features/session/view/login_page.dart';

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
  NutriplantaApp({super.key, SessionStorage? storage, http.Client? client})
    : storage = storage ?? SecureSessionStorage(),
      client = client ?? http.Client();

  final SessionStorage storage;
  final http.Client client;

  @override
  State<NutriplantaApp> createState() => _NutriplantaAppState();
}

class _NutriplantaAppState extends State<NutriplantaApp> {
  late final registration = HttpRegistrationRepository(widget.client, apiBaseUrl);
  late final session = SessionController(
    HttpSessionRepository(widget.client, apiBaseUrl),
    widget.storage,
  );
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
    if (session.user != null) return HomeShell(session: session);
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
      onForgotPassword: () => Navigator.of(context).pushNamed('/recuperar'),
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

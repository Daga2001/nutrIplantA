import 'package:material_ui/material_ui.dart';
import 'package:http/http.dart' as http;
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

import 'features/auth/view/registration_page.dart';
import 'features/auth/data/registration_repository.dart';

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

class NutriplantaApp extends StatelessWidget {
  NutriplantaApp({super.key});
  final repository = HttpRegistrationRepository(
    http.Client(),
    Uri.parse(
      const String.fromEnvironment(
        'API_BASE_URL',
        defaultValue: 'http://10.0.2.2:18000',
      ),
    ),
  );
  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'NutrI-PlantA',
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
    initialRoute: '/register',
    routes: {
      '/register': (context) => RegistrationPage(
        repository: repository,
        onReturnToLogin: () =>
            Navigator.pushReplacementNamed(context, '/login'),
      ),
      // Session implementation is a later story. This is navigation only, not fake login.
      '/login': (context) => Scaffold(
        appBar: AppBar(title: const Text('Iniciar sesión')),
        body: Center(
          child: TextButton(
            onPressed: () =>
                Navigator.pushReplacementNamed(context, '/register'),
            child: const Text('Registrarme'),
          ),
        ),
      ),
    },
  );
}

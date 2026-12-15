import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:nutriplanta/features/auth/data/registration_repository.dart';

void main() {
  test(
    'real Flutter HTTP adapter registers both mobile roles through local gateway',
    () async {
      final client = http.Client();
      final repository = HttpRegistrationRepository(
        client,
        Uri.parse('http://127.0.0.1:18000'),
      );
      try {
        for (final role in ['AGRICULTOR', 'SUPERVISOR']) {
          await repository.register(
            RegistrationInput(
              fullName: 'Mobile Integration',
              username: 'm${DateTime.now().microsecondsSinceEpoch}',
              password: 'Uva-Isabella7',
              confirmation: 'Uva-Isabella7',
              accepted: true,
              role: role,
            ),
          );
        }
      } finally {
        client.close();
      }
    },
    skip: const bool.fromEnvironment('RUN_LOCAL_REGISTRATION')
        ? false
        : 'Requires dedicated local PostgreSQL/auth/gateway stack',
  );
}

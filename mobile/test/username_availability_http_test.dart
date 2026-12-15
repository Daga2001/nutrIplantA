import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nutriplanta/features/auth/data/registration_repository.dart';

void main() {
  test('availability adapter checks canonical response and treats errors as unknown', () async {
    var count = 0;
    final client = MockClient((request) async {
      expect(request.method, 'GET');
      expect(request.url.path, '/api/v1/auth/usernames/availability');
      expect(request.url.queryParameters['username'], 'Ana.Rojas');
      count++;
      return count == 1
          ? http.Response('{"username":"ana.rojas","available":true}', 200)
          : http.Response('{}', 429);
    });
    final repository = HttpRegistrationRepository(
      client,
      Uri.parse('http://localhost:18000'),
    );
    expect(await repository.checkUsernameAvailability('Ana.Rojas'), isTrue);
    await expectLater(
      repository.checkUsernameAvailability('Ana.Rojas'),
      throwsException,
    );
    client.close();
  });
}

import 'package:flutter_test/flutter_test.dart';
import 'package:nutriplanta/features/auth/bloc/registration_cubit.dart';
import 'package:nutriplanta/features/auth/data/registration_repository.dart';

class RecordingRepository implements RegistrationRepository {
  RegistrationInput? received;
  @override
  Future<void> register(RegistrationInput input) async {
    received = input;
  }
}

void main() {
  test(
    'farmer registration sends optional email and consent, then succeeds',
    () async {
      final repository = RecordingRepository();
      final cubit = RegistrationCubit(repository);
      const input = RegistrationInput(
        fullName: 'Carlos Ramírez',
        username: 'carlos',
        password: 'Uva-Isabella7',
        confirmation: 'Uva-Isabella7',
        accepted: true,
      );
      await cubit.submit(input);
      expect(cubit.state.status, RegistrationStatus.success);
      expect(repository.received?.toJson()['role'], 'AGRICULTOR');
      expect(repository.received?.toJson()['email'], isNull);
      await cubit.close();
    },
  );
  test('missing policy is a field error and never reaches the API', () async {
    final repository = RecordingRepository();
    final cubit = RegistrationCubit(repository);
    await cubit.submit(
      const RegistrationInput(
        fullName: 'Carlos Ramírez',
        username: 'carlos',
        password: 'Uva-Isabella7',
        confirmation: 'Uva-Isabella7',
      ),
    );
    expect(repository.received, isNull);
    expect(
      cubit.state.errors['policy_accepted'],
      'Debe aceptar la política de tratamiento de datos personales para registrarse.',
    );
    await cubit.close();
  });
}

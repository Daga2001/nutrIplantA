import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:nutriplanta/features/auth/bloc/registration_cubit.dart';
import 'package:nutriplanta/features/auth/data/registration_repository.dart';

class DeferredRepository implements RegistrationRepository {
  final response = Completer<void>();
  @override
  Future<void> register(RegistrationInput input) => response.future;
}

void main() {
  test('leaving during a request does not emit into a closed BLoC', () async {
    final repository = DeferredRepository();
    final cubit = RegistrationCubit(repository);
    final pending = cubit.submit(
      const RegistrationInput(
        fullName: 'Carlos Ramírez',
        username: 'carlos',
        password: 'Uva-Isabella7',
        confirmation: 'Uva-Isabella7',
        accepted: true,
      ),
    );
    await cubit.close();
    repository.response.complete();
    await expectLater(pending, completes);
  });
}

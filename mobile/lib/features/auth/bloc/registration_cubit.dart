import 'package:flutter_bloc/flutter_bloc.dart';

import '../data/registration_repository.dart';

enum RegistrationStatus { editing, submitting, success }

class RegistrationState {
  const RegistrationState({
    this.status = RegistrationStatus.editing,
    this.errors = const {},
    this.message = '',
  });
  final RegistrationStatus status;
  final Map<String, String> errors;
  final String message;
}

class RegistrationCubit extends Cubit<RegistrationState> {
  RegistrationCubit(this.repository) : super(const RegistrationState());
  final RegistrationRepository repository;
  String _currentUsername = '';
  void clearUsernameError(String username) {
    _currentUsername = username.toLowerCase();
    if (isClosed || !state.errors.containsKey('username')) return;
    final errors = {...state.errors}..remove('username');
    emit(
      RegistrationState(
        status: state.status,
        errors: errors,
        message: state.message == state.errors['username'] ? '' : state.message,
      ),
    );
  }

  Future<void> submit(RegistrationInput input) async {
    if (isClosed || state.status == RegistrationStatus.submitting) return;
    _currentUsername = input.username.toLowerCase();
    final errors = input.validate();
    if (errors.isNotEmpty) {
      emit(
        RegistrationState(
          errors: errors,
          message:
              [
                input.fullName,
                input.username,
                input.password,
                input.confirmation,
              ].any((v) => v.trim().isEmpty)
              ? 'Todos los campos obligatorios deben ser diligenciados.'
              : '',
        ),
      );
      return;
    }
    emit(const RegistrationState(status: RegistrationStatus.submitting));
    try {
      await repository.register(input);
      if (isClosed) return;
      emit(
        const RegistrationState(
          status: RegistrationStatus.success,
          message: 'Su cuenta ha sido registrada correctamente. Puede iniciar sesión.',
        ),
      );
    } on RegistrationFailure catch (error) {
      if (isClosed) return;
      final fields = {...error.fields};
      var message = error.message;
      if (_currentUsername != input.username.toLowerCase() &&
          fields.containsKey('username')) {
        final staleError = fields.remove('username');
        if (message == staleError) message = '';
      }
      emit(RegistrationState(errors: fields, message: message));
    }
  }
}

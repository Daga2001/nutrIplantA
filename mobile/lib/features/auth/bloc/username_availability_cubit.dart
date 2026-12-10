import 'dart:async';

import 'package:flutter_bloc/flutter_bloc.dart';

class UsernameAvailabilityState {
  const UsernameAvailabilityState(this.username, this.available);
  final String username;
  final bool? available;
}

/// Advisory state only: submit-time PostgreSQL uniqueness remains authoritative.
class UsernameAvailabilityCubit extends Cubit<UsernameAvailabilityState> {
  UsernameAvailabilityCubit(this.check)
    : super(const UsernameAvailabilityState('', null));
  final Future<bool> Function(String) check;
  Timer? _timer;
  int _sequence = 0;

  void edit(String username) {
    if (isClosed) return;
    final token = ++_sequence;
    _timer?.cancel();
    final canonical = username.toLowerCase();
    emit(UsernameAvailabilityState(canonical, null));
    if (!RegExp(r'^[A-Za-z0-9._]{4,20}$').hasMatch(username)) return;
    _timer = Timer(const Duration(milliseconds: 400), () async {
      try {
        final available = await check(username);
        if (!isClosed && token == _sequence && state.username == canonical) {
          emit(UsernameAvailabilityState(canonical, available));
        }
      } catch (_) {
        if (!isClosed && token == _sequence) {
          emit(UsernameAvailabilityState(canonical, null));
        }
      }
    });
  }

  void markTaken() {
    if (isClosed) return;
    ++_sequence;
    _timer?.cancel();
    emit(UsernameAvailabilityState(state.username, false));
  }

  @override
  Future<void> close() {
    ++_sequence;
    _timer?.cancel();
    return super.close();
  }
}

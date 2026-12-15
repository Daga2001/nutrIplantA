import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:nutriplanta/features/auth/bloc/username_availability_cubit.dart';

void main() {
  testWidgets(
    '400ms debounce, invalid input, stale responses, offline unknown and409 override',
    (tester) async {
      final requests = <String>[];
      final answers = <Completer<bool>>[];
      final cubit = UsernameAvailabilityCubit((username) {
        requests.add(username);
        final answer = Completer<bool>();
        answers.add(answer);
        return answer.future;
      });
      cubit.edit('inválido');
      await tester.pump(const Duration(milliseconds: 500));
      expect(requests, isEmpty);
      cubit.edit('first.user');
      await tester.pump(const Duration(milliseconds: 399));
      expect(requests, isEmpty);
      await tester.pump(const Duration(milliseconds: 1));
      expect(requests, ['first.user']);
      cubit.edit('second.user');
      await tester.pump(const Duration(milliseconds: 400));
      answers[1].complete(true);
      await tester.pump();
      expect(cubit.state.available, isTrue);
      answers[0].complete(false);
      await tester.pump();
      expect(cubit.state.available, isTrue);
      cubit.markTaken();
      expect(cubit.state.available, isFalse);
      cubit.edit('third.user');
      expect(cubit.state.available, isNull);
      await tester.pump(const Duration(milliseconds: 400));
      answers[2].completeError(Exception('offline'));
      await tester.pump();
      expect(cubit.state.available, isNull);
      await cubit.close();
    },
  );
}

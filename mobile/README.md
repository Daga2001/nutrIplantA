# Android registration source — SCRUM-18

Flutter Android registration source under SCRUM-16.

## Automated tests

- `flutter analyze` and `flutter test` (widget and BLoC tests in `test/`) run on every push to `dguzman` and on pull requests, in the `flutter` job of `.github/workflows/registration.yml`, which also builds the debug APK.
- Robot test (`integration_test/registro_test.dart`): the `android-robot` job starts PostgreSQL, the auth-service and the gateway, boots an Android emulator (API 34) and lets the robot use the real app: open the policy, empty-form and password-mismatch errors, farmer and supervisor sign-up, and a repeated username. Screenshots (`build/capturas/`), a screen recording (`build/video/`) and the server logs are attached to the run as the `robot-android-registro` artifact.
- To run the robot on your own emulator or phone, start the development server on port 18000, build with `flutter build apk --debug --target=integration_test/registro_test.dart --dart-define-from-file=config/development.example.json` and run `bash tool/robot_android.sh`.

Still manual: a check on a physical phone and live Novu email delivery. This is not whole-story acceptance.

See [the portable Android handoff](../docs/registration-android.md) for the exact-source manifest, toolchain/prerequisites, API and policy connectivity, external-machine build/run/test commands, preserved-test inventory and pending manual checklist. Historical website QA remains bound to its reviewed head4c71c6dd, not the changed source. Existing legal text and shared web/server contracts are unchanged.

DAS feature layout:
- lib/main.dart — composition, Material3 theme, registration/login navigation
- lib/features/auth/view/ — registration and supplied legal-policy views
- lib/features/auth/bloc/ — registration lifecycle and400ms advisory username-availability state
- lib/features/auth/data/ — validated request model and real HTTP adapter

Use the recorded Flutter3.50.2/Dart3.14.2 baseline and preserve pubspec.lock. On the other computer, copy config/development.example.json to ignored config/development.local.json and configure the reachable development gateway/PDF. No secrets belong in Dart defines. The emulator gateway default remains http://10.0.2.2:18000; USB devices need reverse forwarding or an authorized reachable development origin. Do not bypass the gateway.

The handoff's commands are for David's other computer only. Debug local HTTP is allowed; release HTTPS/signing/distribution is outside this task. POLICY_DOCUMENT_URL must identify the authorized mobile policy PDF; complete-policy/PDF buttons stay disabled without it. The supplied mobile-policy.pdf is preserved in assets and web public files.

Availability never reserves a username; unknown/offline checks remain neutral and final submission is authoritative. The initial route remains registration, with back/cancel to the login landing and its Registrarme entry; SCRUM-6 login/logout/session work is not implemented here. Atkinson and the supplied Material Symbols Rounded font retain their bundled OFL/Apache license assets and LicenseRegistry entries. Existing web-target/historical results do not replace Android verification; no web surrogate was run for this continuation.

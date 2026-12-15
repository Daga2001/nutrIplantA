# Android registration source — SCRUM-18

Flutter Android registration source under SCRUM-16.

## Automated tests

- `flutter analyze` and `flutter test` (widget and BLoC tests in `test/`) run on every push to `dguzman` and on pull requests, in the `flutter` job of `.github/workflows/registration.yml`, which also builds the debug APK.
- Robot tests (`integration_test/app_test.dart`, which runs the sign-up, session, farm and recovery robots): the `android-robot` job starts PostgreSQL, the auth-service, the diagnostico-service (with the development outbox for verification codes) and the gateway, creates test accounts with `scripts/dev/preparar_cuentas_robot.sh`, boots an Android emulator (API 34) and lets the robot use the real app.
  - Sign-up (HU_NTP_01): policy, empty-form and password-mismatch errors, farmer and supervisor sign-up, repeated username.
  - Sign-in and sign-out (HU_NTP_02, HU_NTP_04): farmer with «Recordarme» (the session survives reopening the app thanks to the phone's secure storage), sign-out from the Menu, researcher on the app (platform hint), supervisor with the second step (code read from the outbox) and the 15-minute lock after five failures.
  - Farms and crops (HU_NTP_07 to HU_NTP_14): register, list, edit and delete a farm and a crop.
  - Password recovery (HU_NTP_03): request the link from the sign-in screen.
  - Evidence: normal runs store no files. Build with `--dart-define=E2E_PAUSA_MS=1500` and run `tool/robot_android.sh` with `EVIDENCIA=1` to get one video per user story (`build/video/HU_NTP_NN.mp4`) and the screenshots taken from it (`build/video/capturas/`); this needs ffmpeg. On GitHub, run the workflow by hand with «evidencia»; the files are deleted after one day. Evidence never goes into the repository.
- To run the robots on your own emulator or phone: start the server with `bash scripts/dev/encender_servidor_robot.sh`, create the accounts with `bash scripts/dev/preparar_cuentas_robot.sh cuentas.env` (from `services/auth-service`), build with `flutter build apk --debug --target=integration_test/app_test.dart --dart-define-from-file=config/development.example.json` plus one `--dart-define` per value in `cuentas.env` and `INTERNAL_API_TOKEN`, and run `bash tool/robot_android.sh`.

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

# Android registration handoff — SCRUM-18

Android testing pending.

This is the authorized Android **source-only** continuation of SCRUM-18 under SCRUM-16. David performs Android testing separately. No Android/Flutter/widget/BLoC/unit/integration/e2e/device tests, builds, emulator/device sessions or mobile runtime harnesses were executed for this change. No APK/AAB is supplied. Existing tests are preserved, not a claim of current success. This handoff does not complete SCRUM-18, shared SCRUM-20 or SCRUM-16 and grants no release, merge or distribution approval.

## Source and decisions

Use Daga2001/nutrIplantA, lowercase `dguzman`, existing draft PR https://github.com/Daga2001/nutrIplantA/pull/1. The task-attached `scrum-18-android-manifest.json` and `scrum-18-android-handoff.md` identify the exact new commit/tree. Check out that full commit, not a moving branch or an older checkpoint:

```text
git clone --branch dguzman https://github.com/Daga2001/nutrIplantA.git
git -C nutrIplantA checkout --detach <full-head-from-the-attached-manifest>
git -C nutrIplantA rev-parse HEAD
```

Source begins at `4c71c6dd2307b85c02d91dcaec213bcc5312d68c`. Independent website QA APPROVE / EM ACCEPT WITH NOTES applies only to that historical head, tree `3e460d440b07a0cdcb042884472f83c9f6b05a27`, not to the new head. Shared web/server/notification source, migrations, existing tests, dependencies, legal summaries/PDFs and workflow files are unchanged. Historical web documents describe their earlier stage, not this stage's acceptance.

Authoritative sources: current SCRUM-18 and SCRUM-16 (A1–A7 override older mandatory-email/dropdown requirements); DAS v3.0 sections3.1,5.8,6.5; original supplied Claude `Main.dc.html`, `README.md`, `canvas.json`, `M02_Registro`, `M02b_Registro_errores`, `M02c_Politica`, `M02s_Registro_supervisor`, supervisor shared equivalents and `np.css`. The full immutable design package is on task t_2980f60b, also preserved on t_1a396de9; canonical Jira originals are SCRUM-5. Imported gray placeholders are export limits, not intended UI.

### Already present, retained

- Feature separation `lib/features/auth/{view,bloc,data}`, Cubit/BLoC lifecycle, HTTP adapter and real gateway endpoints, bundled fonts/icons/licenses.
- `/login` has the `Registrarme` entry; cancel/back and successful registration return there. The current app initially opens `/register`; back/cancel reaches the login navigation landing. This is deliberately **not** the later login/session story; there is no fake session or role bypass.
- Name3–100; username4–20 ASCII letters/digits/dot/underscore/no spaces. Availability is advisory, debounced400ms; sequence/canonical guards discard stale replies and final409 is authoritative. Offline/429/unknown does not reserve or block submission.
- Password8–64, ASCII upper/lower/digit and Unicode-aware special-character rule, confirmation and independent Mostrar/Ocultar controls. Exact backlog error strings are retained even where the illustrative prototype uses a different password-error sentence.
- Optional recommended email and exact note; only the empty string becomes null. Supplied email is validated, limited to100 and checked for case-insensitive uniqueness on the server. Do not silently trim passwords or turn whitespace-only email into absent email. Server email validation remains authoritative beyond the client's advisory format check.
- Two role cards only, `AGRICULTOR` and `SUPERVISOR`, with original explanations. Both become `APROBADO` (active) on the unchanged server. No researcher/admin mobile self-registration.
- Required consent, M-02c policy summary/navigation, original PDF. The API records server UTC time and version1.0; the client sends `policy_accepted`, never a trusted client time/version.
- Inline fields, general failure, disabled duplicate-submit/loading label,30s POST timeout,10s availability timeout and dispose guards. Success clears password controllers and shows `Su cuenta ha sido registrada correctamente. Puede iniciar sesión.` before returning to login.

### Changed in this continuation

- Count name/password/email using Dart Unicode code points (`runes.length`), matching Python/Pydantic character-count semantics rather than UTF-16 units. ASCII username semantics stay unchanged. Combining sequences are not silently normalized into a different policy.
- The unchanged website already counts password code points, but still uses JavaScript UTF-16 length for name/email. This source-level edge case is recorded for EM, not silently corrected in the accepted website slice; it does not prevent mobile gateway integration or reopen historical QA. Server limits remain authoritative.
- Complete original tooltip purpose/rules/examples and emphasis, including the role help and supervisor-specific example. Restore the supplied sky-blue/bordered help styling without replacing the form/architecture.
- Restore recommended-email lead emphasis and original filled error icons. No legal text or new product copy is introduced.
- Provide a non-secret development configuration template and this portable external-machine handoff.

## Project/toolchain prerequisites — on David's other computer

Use the project baseline, not an inferred replacement stack:

| Source | Recorded requirement |
| --- | --- |
| mobile/README, existing CI | Flutter3.50.2 stable / bundled Dart3.14.2 |
| mobile/.metadata | Flutter revision7ba05ddf9b7af365a5d690bd7c42718d74a17a75, stable |
| mobile/pubspec.yaml | Dart `^3.14.2`; app1.0.0+1 |
| mobile/pubspec.lock | Dart>=3.14.2<4.0.0; Flutter>=3.47.0; preserve this lockfile |
| Android settings | Android Gradle Plugin9.3.1; Kotlin2.4.20; Flutter loader1.0.0 |
| Android wrapper properties | Gradle9.5.0 |
| Android app Gradle | Java/Kotlin target17; compile/min/target SDK and NDK delegated to Flutter |
| Locked dependencies | material_ui1.12.0 (manifest constraint^1.1.0), flutter_bloc9.1.2, http1.6.0, url_launcher6.3.3 |

Install/configure the baseline Flutter SDK and Android development prerequisites using the official OS-specific guide. Choose a JDK runtime compatible with the recorded Gradle/AGP versions; Java target17 alone is not a runtime compatibility check. Let Flutter's diagnostics identify SDK/NDK/platform/build-tool requirements, device authorization and local paths. Do not guess David's OS/device or copy another machine's `local.properties`, Gradle caches or SDK paths. Network access for SDK/package/Gradle artifacts is an external prerequisite. Any compatibility failure should be reported with the actual version/error before changing pins.

Official references: https://docs.flutter.dev/install ; https://docs.flutter.dev/platform-integration/android/setup ; https://docs.flutter.dev/deployment/android ; https://docs.flutter.dev/testing/overview ; https://developer.android.com/build/releases/gradle-plugin ; https://docs.gradle.org/current/userguide/compatibility.html ; https://developer.android.com/tools/adb#reverseports .

All commands below are **instructions for the other computer**, not commands executed for this source-only task:

```text
cd nutrIplantA/mobile
flutter --version
flutter doctor -v
flutter devices
flutter pub get
flutter analyze
```

If diagnostics require Android licenses, David reviews/accepts them there. Do not run `pub upgrade`, replace project templates or change AGP/Kotlin/Gradle pins as an automatic workaround. Review `git diff` after setup; generated local files are not source changes. Retain the lockfile.

## Non-secret configuration and API connectivity

Copy `mobile/config/development.example.json` to `mobile/config/development.local.json` using the other computer's file manager or shell. The local copy is ignored. These compile-time Dart defines are **public in the app binary**: never place JWT secrets, database passwords, provider/API keys or credentials in them.

- `API_BASE_URL`: existing configurable development **gateway origin**, not auth-service or production. Calls resolve to `/api/v1/auth/register` and `/api/v1/auth/usernames/availability`; use an origin, not an assumed path prefix. Default template uses the Android emulator host alias `http://10.0.2.2:18000`.
- `POLICY_DOCUMENT_URL`: reachable authorized **mobile** policy PDF. The template points to the unchanged `frontend/public/registration/mobile-policy.pdf` through a local static server. This is not a new production URL. Without this define the existing complete-policy/PDF buttons are disabled; M-02c summary/back still work. Both buttons open that PDF in an external handler; verify actual Android behavior, not an assumed browser download.

Have the approved development auth/gateway/PostgreSQL stack prepared using `docs/registration.md` (explicit migrations; never production; no automatic schema generation). Map the existing gateway to local port18000 or adjust the local JSON to the actual approved gateway origin. Website QA's isolated gateway used18100; that is a historical choice, not an additional service. Android must reach the **gateway** so its rate limiter and role boundary remain in the path. No Novu configuration or worker start is needed for farmer/supervisor registration.

To serve only the preserved public policy assets from the repository root on that computer:

```text
python3 -m http.server 15183 --bind 127.0.0.1 --directory frontend/public
```

Use the OS's Python3 launcher if named differently. If the backend/policy server are on the emulator's host, the example10.0.2.2 origins apply. For a physical Android device connected/authorized by USB to that same host, use:

```text
adb -s <ANDROID_DEVICE_ID> reverse tcp:18000 tcp:18000
adb -s <ANDROID_DEVICE_ID> reverse tcp:15183 tcp:15183
```

Then change the local JSON origins to `http://127.0.0.1:18000` and `http://127.0.0.1:15183/registration/mobile-policy.pdf`. Do not use loopback on a physical device without reverse forwarding; it otherwise means the phone itself. If using an already authorized remote development HTTPS gateway, use its provided origin and reachable PDF, not guessed private addresses. LAN exposure/firewall changes belong to the environment owner and are not needed with USB forwarding.

Debug-only Android manifest permits local HTTP; main/release keeps HTTPS enforcement. This task does not configure release signing, distribution or live hosting. The current release block retains template debug signing and is **not release-ready**.

## External build/run and existing automated checks

From `mobile` on David's computer, after prerequisites and API/policy connectivity:

```text
flutter test
flutter build apk --debug --dart-define-from-file=config/development.local.json
flutter run -d <ANDROID_DEVICE_ID> --debug --dart-define-from-file=config/development.local.json
```

Use an Android device ID, not Chrome/web/desktop. Expected debug output location after a successful build is `mobile/build/app/outputs/flutter-apk/app-debug.apk`; none was generated here. Do not run a release build/distribution as part of this handoff.

The preserved `test/` files include validation/Cubit, username advisory/HTTP/race, widget/lifecycle/configuration, layout/role/icon and policy checks. `flutter test` does not itself establish device acceptance. `test/registration_http_test.dart` is an opt-in real-HTTP host test; its source specifically uses `http://127.0.0.1:18000` and creates two synthetic mobile-role users. It is skipped without `RUN_LOCAL_REGISTRATION`; unlike app configuration, that test does **not** read `API_BASE_URL`. Only with a dedicated disposable local auth/gateway/PostgreSQL stack on that exact host port:

```text
flutter test test/registration_http_test.dart --dart-define=RUN_LOCAL_REGISTRATION=true
```

Do not enable this against production or claim its explicit default skip as a passed integration test. Do not start provider sends or weaken rate limits. Respect Retry-After between repeated registrations. Existing automated files are preserved verbatim; no new suites were added in this coding-only stage.

## Manual Android checklist — NOT EXECUTED

Record actual device/OS/SDK/toolchain/head, expected vs actual result and screenshots when David runs these. Each item remains pending:

1. Cancel/back from the initial register page reaches the navigation-only `Iniciar sesión` landing; `Registrarme` reopens an empty form. Later login/session functionality is not an acceptance expectation here.
2. Compare M02/M02s at390px logical width plus the device's actual size: scroll, keyboard insets, field/rule layout,60px primary buttons, Atkinson font, rounded icons, help labels/examples/blue styling and role-specific copy. Native visual fidelity has not been accepted from source review.
3. Name: empty,2,3,100,101 Unicode code points; leading/trailing spaces trim; no invented ASCII-name restriction. Verify supplementary-plane characters are counted once, not as two UTF-16 units.
4. Username:3/4/20/21, ASCII allowed punctuation, accents, spaces. Check live rules,400ms advisory, unknown/offline/429 neutrality; rapidly edit multiple candidates and verify no stale green/taken state. Create a case-only duplicate and exercise authoritative409, including editing while POST is pending.
5. Password:7/8/64/65 code points; missing upper/lower/digit/special, accented letters alone not a special, valid punctuation/underscore; supplementary characters near both boundaries. Confirmation mismatch/empty, hide/show both fields, no field clearing on visibility toggle. Do not capture real passwords in reports.
6. Email: empty succeeds as null; malformed/over100 is inline error; supplied valid email succeeds; case-insensitive duplicate is inline409. Empty optional email is not a missing required field. Keep the exact recommended note and no-email path. Unusual email formats remain server-authoritative.
7. Consent unchecked displays `Debe aceptar la política de tratamiento de datos personales para registrarse.` Opening M02c does not imply acceptance. Check complete-policy/PDF actions with configured URL, back returns preserving form/role/checkbox, and server stores version1.0/time only after acceptance.
8. Submit with missing required values: `Todos los campos obligatorios deben ser diligenciados.` Verify field messages; invalid password `La contraseña no cumple los requisitos mínimos de seguridad.`, mismatch `Las contraseñas no coinciden.`, invalid email `El correo electrónico ingresado no tiene un formato válido.`, duplicate email `Ya existe una cuenta registrada con este correo electrónico.` Name/username wording is in the original M02b/source.
9. Register a new Agricultor and a new Supervisor, each with and without email using synthetic users in the disposable development database. Expected: exactly one submission while loading, server201, selected role and `APROBADO`; exact success message and login return. No session is fabricated and no researcher/admin choices appear. Authorized server owner can read back role/status/consent without exporting password hashes.
10. Loss of connectivity/timeout/unexpected response: `No fue posible completar el registro. Intente nuevamente.`, form remains usable and password does not leak. Back/cancel during advisory or pending submit must not update a disposed page. A timed-out POST can have committed on the server; don't infer rollback or automatic reservation/retry from a client error.
11. Android system back, policy external viewer return, orientation and app restart: record actual navigation/retained-state behavior. Native lifecycle, PDF intent handling and device-network behavior remain unknown until exercised.

Report failures against SCRUM-18/SCRUM-20 through David/EM (or the focused task thread), with full commit, sanitized exact command/exit or HTTP status, toolchain/device, steps and screenshots. Do not include credentials, tokens, raw real personal data, passwords or hashes. Shared-contract defects need EM/architect ownership; do not silently alter the accepted server/web/notification contracts to make an Android check pass.

## Recorded source-only checks and remaining limits

The task report contains actual static diff/whitespace, import/asset path and SHA-256 preservation results. No Dart/Flutter executable was found on PATH for this run; no formatter/analyzer, mobile test, build, runtime or native visual claim is made, and no tooling was installed. The new source still requires David's analyzer/build/test/device verification. Automated mobile CI remains `if: false`; hosted web/server results, if any, are reported separately at the exact head, not substituted for Android verification.

Original legal summaries/PDFs are unchanged; optional-email policy wording awaits approved text. Historical website dependency/migration/consent notes and provider at-least-once/no-recall limitations remain as recorded, not remediated here. No live Novu/provider setup, delivery verification, merge, auto-merge, deployment or store publication occurred.

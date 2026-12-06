# Mobile registration

Flutter Android client for SCRUM-16. This is a functioning registration implementation, not proof of native Android acceptance. See ../docs/registration.md for exact outstanding criteria.

DAS feature layout:
- lib/main.dart — composition, Material3 theme, registration/login navigation
- lib/features/auth/view/ — registration and supplied legal-policy views
- lib/features/auth/bloc/ — registration lifecycle and400ms advisory username-availability state
- lib/features/auth/data/ — validated request model and real HTTP adapter

Use Flutter3.50.2/Dart3.14.2. Run flutter pub get, flutter analyze, flutter test. Optional real local test: flutter test --dart-define=RUN_LOCAL_REGISTRATION=true. Start a dedicated PostgreSQL, auth and gateway first. API_BASE_URL is configurable; the Android emulator default is http://10.0.2.2:18000 (gateway, not an auth-service bypass).

Native verification needs Android SDK and a device/emulator; neither is claimed here. Build example: flutter build apk --debug --dart-define=API_BASE_URL=http://10.0.2.2:18000 --dart-define=POLICY_DOCUMENT_URL=<authorized-mobile-policy-pdf-url>. The supplied mobile-policy.pdf is preserved in assets and the web static assets. No provider/private credentials belong in Dart defines. Debug local HTTP is allowed; release HTTPS is required.

The web target is only a local rendering/test harness; it does not replace the requested Android app. Both roles have exercised the rebuilt full UI→gateway→auth→PostgreSQL path, but no APK/device acceptance is claimed. Availability never reserves a username; unknown/offline checks remain neutral and final submission is authoritative. The login landing screen only verifies navigation; SCRUM-6 login/logout/session work is outside this slice. Atkinson and the supplied Material Symbols Rounded font have bundled OFL/Apache license assets and LicenseRegistry entries. Reference-based layout/role/icon/policy tests do not replace native visual verification.

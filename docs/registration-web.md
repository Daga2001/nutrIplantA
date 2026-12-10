# Researcher website registration — SCRUM-19

This is a draft website review candidate, not acceptance of the whole SCRUM-16 story, all shared QA, or a release. Android testing pending.

## Implementation and preservation

The starting checkpoint is the complete preserved tree `ca04750e431142b567e3e398d576ffef3907d5ef`, based on fork main `9dc8509679919a110beff7dc394498f8dfdc00bb`. All 294 starting file hashes were verified before changes. Existing shared registration support and mobile source are preserved; no mobile source was edited or executed in this website task.

The bounded website changes:
- Restore the approved “Registrarme” entry to `/register` from the existing login page, without implementing the later login story or redesigning its screen.
- Preserve fixed Investigador registration, optional email, inline errors, live advisory username availability, consent and pending outcomes.
- Bind the completed/no-email view to the email actually submitted, not later form edits while the request is in flight.
- Keep `new-password` autocomplete on both password fields when “Mostrar” changes their visible input type.
- Count password length in Unicode characters, matching the server's existing8–64-character validation rather than JavaScript UTF-16 units.
- Associate help controls and advisory duplicate errors with their field/tooltip text; preserve the supplied tooltip emphasis.
- Preserve Uvicorn's structured access-log arguments while redacting username availability queries in gateway/auth logs. Real-formatter regressions also retain HTTPX URL-object redaction; successful requests must not cause formatter exceptions.
- Match the provided W02 typography, controls, icons, focus/hover details and W02b/W02c states. No legal text was changed.
- Limit default Playwright selection to website registration specs; retain the mobile spec separately. Verification CI targets lowercase `dguzman`, has no deployment job, and leaves its retained mobile job disabled.

The auth/notification producer, UUID-only queue, restricted worker and exact-body-version Novu adapter are unchanged from the accepted starting checkpoint. Registration commits before delivery is attempted. Local worker HTTP transports are LOCAL mocks; no live Novu organization, workflow, recipient, idempotency enablement, receipt or email delivery is validated. At-least-once delivery, cross-body-version duplicate and no-recall limitations in [registration.md](registration.md) remain unchanged.

## Local reproduction

Use the already migrated, dedicated local PostgreSQL test database, never production. The verification environment uses PostgreSQL16 at `127.0.0.1:55432/nutriplanta_test`, with schemas `auth`, `diagnostico` and `procrastinate`. Set `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `REGISTRATION_TEST_DATABASE_URL` (SQLAlchemy Psycopg URL), `NOTIFICATION_TEST_CONNINFO` and a local-only `JWT_SECRET_KEY`. Do not put credentials in Vite variables or reports. The API does not install schemas at startup.

Start separate loopback-only processes, each from the indicated directory:
1. `services/auth-service`: `uvicorn auth.main:app --host 127.0.0.1 --port 18101 --no-proxy-headers`.
2. `gateway`: `AUTH_SERVICE_URL=http://127.0.0.1:18101 uvicorn app.main:app --host 127.0.0.1 --port 18100 --no-proxy-headers`.
3. `frontend`: `API_PROXY_TARGET=http://127.0.0.1:18100 npm run dev -- --host 127.0.0.1 --port 15183 --strictPort`.
4. From the unmodified extracted supplied design project: `python3 -m http.server 15184 --bind 127.0.0.1`.

Use Node24 and the lockfile (`npm ci`). From `frontend`, run `npm run lint`, `npm test`, `npm run test:e2e:types`, and `npm run build`. With the stack ready, run `WEB_BASE_URL=http://127.0.0.1:15183 REFERENCE_URL=http://127.0.0.1:15184 EVIDENCE_DIR=<absolute-output-directory> npm run test:e2e`. System Chromium is configured at `/usr/bin/chromium`. Registration creates synthetic local accounts and queued intents, never live notifications. Keep the default single worker. Repeated runs may encounter the real registration rate limiter; respect its `Retry-After` rather than weakening the limit or spoofing peers.

For the affected server packages, run their existing Ruff/mypy/import-linter gates. Auth tests use `pytest --cov=auth --cov-fail-under=80`; the real-PostgreSQL files skip if their dedicated database variables are absent. Gateway uses `PYTHONPATH=. pytest tests`. The focused diagnostico selection is its `test_notification*`, `test_novu_provider`, `test_registration_notification_worker`, and two `test_registration_worker*_postgres` files; local mocks in these tests are not provider-delivery evidence. No queue worker with real provider configuration should be started for this reproduction.

## Current verification evidence

Task `t_1a396de9` retains commands, working directories, actual exits, source SHA-256 maps, JUnit results, database readback and screenshot pairs. Initial RED results and harness setup failures are retained, not erased. The early legacy-port browser attempt is excluded from current-source acceptance; the isolated ports above were verified afterward. A database-readback assertion initially assumed the wrong timestamp ordering; the service records consent immediately before creating the dataclass timestamp, and the assertion was corrected without changing application or database behavior.

Browser coverage includes with-email/no-email creation; case-insensitive username/email conflicts; consent, name, username, password, confirmation and email errors; direct invalid/admin/client-policy-version bypass rejection; pending-account login refusal; cancel, login/register and policy/PDF navigation. Row readback verifies the stored role/status, optional email, server UTC consent version1.0 and Argon2id, without exporting password hashes.

Visual basis: unmodified `W02_Registro.dc.html`, `W02b_Registro_listo.dc.html`, `W02c_Politica.dc.html` and `np.css` from the supplied five-file Claude package. The form uses the export's own sample field values for comparison and a unique synthetic username only for its later real submission. Matching viewport sizes are1280×1660,1280×960 and1280×1560. Evidence includes full real application/reference PNGs, raw pixel differences, loaded-font status and text/control/style/geometry checks, not just geometry. Small residual raster differences in the optional label/help capture are recorded in the comparison JSON, not described as pixel-identical. W02b/W02c pairs were pixel-identical in the local Chromium comparison. These developer checks are not independent visual QA approval.

## Explicit limits

- Android testing pending.
- Independent website QA, live-provider acceptance and whole-story acceptance remain separate.
- Fresh npm audit retains six legacy findings: one high, five moderate, zero critical. No forced React Router/react-query migration was attempted.
- The prior diagnostico Alembic check's six pre-existing index/ORM metadata differences remain documented; no unrelated migration was generated or applied.
- Optional-email legal wording remains a pending approved-text change, not authority to edit the legal PDFs or block this website slice.
- Existing dependency/router deprecation warnings are retained. Local success is not a claim that remote CI ran; consult the exact published head's checks.
- The unchanged bundled font license has trailing whitespace at `mobile/assets/OFL.txt:21`; the scoped web diff is whitespace-clean. The license/mobile source was preserved rather than reformatted.
- Only the authorized fork and lowercase `dguzman` branch may be updated normally. Only David merges; no auto-merge, deployment or distribution is authorized.

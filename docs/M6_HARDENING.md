# M6 — Hardening & pilot readiness (security review)

Date: 22 December 2026. Scope: backend + admin-web hardening, backup/restore,
pilot documentation. **All data remains synthetic.** Disabled adapters
(online payment, push, SMS/email) remain disabled and labelled. Nothing here
is a claim of production readiness: the PRD §14 release gate also needs
school sign-off on policy/content (see `docs/SCHOOL_DECISIONS.md`) and a
physical-device/browser eyeball pass that has not happened yet.

## Threat model (summary)

Assets: student/guardian/teacher identities and guardian links, attendance,
marks (pre-publication especially), fee ledger/receipts, audit trail.
Actors: unauthenticated internet attacker, a legitimate low-privilege user
(student/parent/teacher) probing other children's/classes' records, a
compromised staff account, a malicious/compromised client device.
Trust boundaries: Android app and admin-web are untrusted clients; the
backend is the only authority (object-level authz on every request,
deny-by-default, tampered IDs → 403/404 without leaking existence).
Out of scope for this milestone: school network/host compromise, payment
gateway (not chosen), FCM/SMS providers (not configured).

## Fixed in M6 — backend

- Security headers on every response (incl. errors/preflights):
  `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy: no-referrer`, API CSP `default-src 'none';
  frame-ancestors 'none'; base-uri 'none'; form-action 'none'`
  (CDN-scoped CSP only for dev docs paths), `Permissions-Policy`,
  COOP/CORP, `Cache-Control: no-store` on `/v1/auth/*`. HSTS only when
  `MSD_ENV=production` or `MSD_FORCE_HTTPS=1`. `/docs`, `/redoc`,
  `/openapi.json` disabled in production.
- Rate limiting: login (env-configurable `MSD_LOGIN_RATE_LIMIT` /
  `MSD_LOGIN_RATE_WINDOW_SECONDS`, default 10 failures / 5 min per
  identifier+IP) plus new activation (10/60s/IP) and refresh (30/60s/IP)
  failure limiters; standard error envelope + `Retry-After`.
  **Limitation:** in-memory, per-instance — multi-instance deployments
  need a shared limiter (e.g. Redis) before pilot scale-out.
- Request-ID: validated incoming `X-Request-ID` or generated; shared by
  error envelope, response header, audit events and logs.
- Structured JSON logging to stderr with recursive redaction of
  password/token/authorization/secret keys and Bearer/JWT/`key=value`
  scrubbing; paths logged without query strings; unhandled exceptions log
  type only. No secrets or message bodies in logs.
- Audit gaps closed: `user.activate`, `auth.login_failed` (real accounts
  only), `auth.refresh_token_reuse`, `auth.switch_role`. Already covered
  and re-verified: people/student create+update (role grants in metadata),
  invite reissue, revoke-sessions, disable/enable, guardian-link
  create/update, import commit, marks lifecycle incl. publish/correction,
  fee payment/reverse/waive/cancel/concessions/invoice generation/webhook
  settlement, attendance submit/lock/unlock/correction, academics/
  timetable/homework/notices/calendar writes. By design unaudited:
  attendance draft-mark saves and student self-actions (submit/lock are
  audited). No standalone role-grant/revoke or guardian-link-delete
  endpoint exists.
- Refresh-token reuse detection already existed (reusing a rotated or
  logged-out token revokes all the user's sessions); M6 added the audit
  event and a test. Argon2id passwords, generic login errors with
  timing-parity dummy verify — verified, unchanged.
- CORS: `MSD_CORS_ORIGINS` (legacy `CORS_ORIGINS` still read); `*` is
  dropped and never combined with credentials; methods/headers enumerated;
  `Retry-After`/`X-Request-ID` exposed.
- Config validation: `MSD_ENV=production` fails fast on weak/default/
  placeholder `JWT_SECRET` (<32 chars), `MSD_SEED_DEMO=true`, wildcard
  CORS, or a SQLite `DATABASE_URL`; the same issues warn-only in dev.
  `python -m app.seed` refuses to run in production.
- Dependencies: `requirements.txt` exact pins verified equal to installed
  versions, `pip check` clean. Transitive deps are not locked (no
  lockfile) — remaining gap.

## Fixed in M6 — admin-web

- Token storage: access token in memory only (never persisted); refresh
  token + profile in `sessionStorage` (tab-scoped; closing the tab ends
  the session). Reload silently refreshes via `POST /auth/refresh`.
  Legacy `localStorage` copies purged; no `localStorage` use remains.
- Session expiry: non-auth 401 clears the session and returns to login
  with a message; login 429 shows a generic rate-limit message honouring
  `Retry-After`. Error banners surface the backend `request_id` as a
  reference id.
- Accessibility: skip-to-content link, landmarks, label wiring
  (`htmlFor`/`id`/`aria-describedby`), modal focus trap + Esc + focus
  restore, tab arrow-key navigation, contrast fixes, 3px focus-visible
  outline, reduced-motion spinner, live-region loading/empty/error
  states. Code-level targeted fixes — **not** a WCAG audit; no
  screen-reader pass yet.
- Static-host headers: `admin-web/nginx.conf` (used by the Dockerfile)
  enforces CSP, `nosniff`, frame deny, referrer/permissions policies,
  COOP, SPA fallback and cache policy. `connect-src` is deliberately
  broad (`'self' https:` + localhost) until the production API origin is
  known — tighten it then (see `admin-web/README.md`). HSTS is present
  but commented out until served over HTTPS. Non-nginx hosts must
  reproduce these headers or the protections do not exist.

## Fixed in M6 — Android (step 4)

- Token storage: access/refresh tokens and the cached user profile are
  encrypted with a non-exportable Android Keystore AES-256-GCM key
  (fresh IV per value, platform APIs only, no new dependencies); only
  Base64 ciphertext sits in SharedPreferences. Upgrading from M5 or
  earlier deletes the old plaintext tokens/profile/cache and forces a
  fresh sign-in. If the Keystore is unavailable the session is not
  persisted — no plaintext fallback. Logout/role-switch/session-expiry
  wipe tokens + cache as before.
- Cleartext: main/release network security config is HTTPS-only with no
  exceptions (M5 local-host exceptions removed). Cleartext to emulator /
  LAN-IP dev backends works only in debug builds via the `src/debug`
  override, which is never packaged into release.
- Release config: versionName `0.6.0-m6`, versionCode 6, label
  "MSD Portal (M6)"; R8 minify + resource shrinking enabled; signing
  reads `android/keystore.properties` (gitignored) or `MSD_KEYSTORE_*`
  env vars — no keystore/secret in the repo, unsigned without them.
- Accessibility (targeted): polite live regions on offline/error/loading
  states, button role + 48dp target on refresh and sign-out controls.
  Not a screen-reader audit; no device pass yet.

## Backup / restore

`backend/scripts/backup.py` and `backend/scripts/restore.py` (stdlib
only): Postgres via `pg_dump -Fc` / `pg_restore --clean` with the password
passed via `PGPASSWORD` only; SQLite via the online-backup API. Both
refuse to overwrite without `--force`.

Drill actually executed 22 Dec 2026 on a synthetic seeded SQLite DB:
backup (1,155,072 bytes) → restore to a fresh file → **42 tables,
408 rows source = 408 rows restored, per-table counts identical,
`integrity_check` ok**. The Postgres path is untested (no Postgres
server/client tools in the build VM).

## PostgreSQL — still unproven

No `psql`/Postgres/Docker in the build VM, so no real-Postgres run was
possible. Next-best evidence: `alembic upgrade head` on fresh SQLite →
`0004 (head)`, 43 tables; models/migrations use only portable types
(String/Integer/Boolean/Date/DateTime/Float/Text/FK), no
JSONB/ARRAY/SERIAL/raw SQL; `docker-compose.yml` and `render.yaml` parse
as valid YAML with env keys/ports consistent with backend config.
**Unproven:** actual Postgres migration run, psycopg connectivity,
tz-aware datetime behaviour, full test suite against Postgres.
Known flag: migrations are metadata-driven (`create_all`/
`create(checkfirst=True)`) — fresh installs are fine, but future column
changes will not be applied by them; write explicit migrations from the
next schema change.

## Remaining / not done in M6

- Android offline-cache payloads (dashboard/notices/academics/fees JSON)
  are still stored unencrypted in SharedPreferences (owner-scoped, wiped
  on logout/role switch). Tokens/profile are encrypted (below); cache
  encryption is a remaining gap.
- No MFA for privileged accounts (PRD wants it; school decision + work).
- Admin refresh token in `sessionStorage` is still readable by any
  script on the origin; the real fix (HttpOnly cookie + CSRF) needs
  backend work and is not claimed.
- Mid-session admin access-token expiry forces re-login (refresh only
  on page load).
- Rate limits are per-instance; no Redis/shared limiter yet.
- No crash-free instrumentation (PRD §14 target ≥99.5% is a target to
  instrument, not a measured number), no load/performance pass, no
  dependency/secret scanning in CI (there is no CI yet).
- Nothing deployed; `docker-compose.yml`/`render.yaml` untested against
  real hosts. `render.yaml` is a synthetic demo blueprint
  (`MSD_SEED_DEMO=true`, no `MSD_ENV`); setting `MSD_ENV=production`
  there will now correctly refuse to start until seeding is turned off.
- Repo is still public (exposes logo, PRD, synthetic demo accounts) —
  making it private is the owner's call and should happen before any
  release is published.
- Not eyeballed on a physical device or in a real browser yet.

## Verification (M6)

- Backend: `cd backend && .venv/bin/python -m pytest -q` →
  **91 passed** (74 pre-existing + 17 new in `tests/test_m6_hardening.py`),
  1 pre-existing Starlette/httpx deprecation warning.
- Admin-web: `npm run build` (`tsc -b && vite build`) passes;
  `npm run typecheck` passes.
- Backup/restore drill: see above (408 = 408 rows).
- Secret scan of changed files: no real-format credentials
  (placeholders only).
- Android: `gradle-local.sh assembleDebug` + unit tests (incl. new
  TokenCryptoTest) + live smoke vs seeded backend; release minify
  verified with `assembleRelease` (unsigned, no keystore in repo).

# MSD Public School Portal — M6 hardening (backend + admin-web; Android pending)

The MSD Public School Portal, built from the supplied development package following the
approved implementation plan (`MSD_Implementation_Plan.md`): PRD governs behaviour, UI spec
+ design tokens govern presentation, collages guide layout only. Milestones so far:
foundations/design system/app shell (M0+M1), identity & admin core (M2), and attendance,
notices, notifications, calendar and role dashboards (M3, Android wired to the real API
in M3 step 3), homework, assessments/marks and report cards in the backend (M4 step 1), and
fees, invoices, manual payments and receipts in the backend (M5 step 1, last
section; Android/admin wiring follows).

> **All data is synthetic demo data** (seeded, fictional names/classes/notices, labelled
> in-app). Sign-in, roles, attendance, notices and dashboards are real and checked by the
> backend. Homework/results (M4) and fees/payments (M5) exist in the backend API
> but are not yet wired into the Android/admin UIs. There is **no real payment
> gateway** (online payment is a disabled, labelled adapter until the school
> chooses a provider; staff-recorded manual payments + receipts are real), no
> push notification, and no real student data in this build.

## What's here

```
msd-school-portal/
├── android/    Kotlin + Jetpack Compose app (minSdk 29, compile/target SDK 35)
│   ├── app/                  API-wired app (M3): sign-in, dashboards, attendance, notices
│   └── core/designsystem/    tokens → typed Kotlin, theme, reusable components
├── preview/    static web preview (phone frame) of the same demo — open index.html
├── backend/    FastAPI API (M2–M5): auth, people, timetable, attendance, notices, calendar, homework, marks, fees/payments
├── admin-web/  React/TS admin console (M2), wired to the backend
├── docs/       M2/M3/M4/M5 API contracts
├── docker-compose.yml / render.yaml   local stack / Render blueprint (untested deploy)
└── README.md   this file
```

## Demo flow (M0+M1 slice — historical; superseded by the M3 Android section below)

1. **Splash** — navy, official school logo unmodified in a white tile, DEMO badge.
2. **Sign in** — enter any ID and password (demo only; nothing is checked or sent).
3. **Select role** — Student / Parent / Teacher. In the full app only school-granted
   roles appear; the demo lets you preview all three.
4. **Student dashboard** — attendance 96%, fees due ₹20,100 (read-only — students never
   see a Pay button), 3 homework pending, result 89.6%. Academics tab: attendance ring,
   homework, timetable, subject marks. Fees tab: itemised breakdown.
5. **Parent dashboard** — child switcher (Kabir VIII-A / Ira V-B); switching updates
   every number atomically. Fees tab shows the breakdown with online payment visibly
   **disabled** ("not enabled in demo") — payment switches on only after the school
   approves a gateway. Leave / PTM shortcuts explain themselves as demo-only.
6. **Teacher dashboard** — assigned classes, next lesson, attendance pending, grading
   queue, My Classes. Classes/Tasks tabs show rosters summary, attendance and grading
   queues as labelled demo states.
7. **More tab** — theme System/Light/Dark (dark mode really works), Reduce motion
   toggle, Glass navigation on/off (solid fallback), switch role, sign out.

The web preview in `preview/index.html` mirrors the same flow in a phone frame with
presenter role-jump buttons — handy for a projector. It is a visual preview, not the app.

## What is real vs synthetic/disabled

| Real in this slice | Synthetic / disabled (labelled in-app) |
|---|---|
| Design tokens mapped 1:1 to typed Kotlin (light + dark), parity unit test | All seeded people, classes and notices are synthetic demo data |
| Reusable components: buttons, fields, cards, metric cards, list rows, status pills, chips, child context selector, floating glass bottom nav with opaque fallback, attendance ring | Homework/results (M4) and fees (M5) in the backend API, not yet in the UIs; **online payment disabled + labelled** (no gateway chosen), manual payments/receipts real |
| Real sign-in + server-granted roles, role dashboards, attendance-taking, notices inbox with acknowledge, notifications inbox, calendar — all from the API (M3) | Push notifications: disabled adapter (`push_disabled`); in-app inbox is the record |
| Child switcher updates all parent values atomically from the dashboard payload | Leave applications, PTM booking, grading: not in this build |
| Dark mode, 48dp touch targets, TalkBack labels on key controls, offline cache with stale banner | Not yet run on a physical device/emulator by the build team (see M3 gaps) |

Official logo: used unmodified, always inside a white rounded tile (the supplied file is
212×188 with a white background). The illustrative crest/campus photo and all names/numbers
from the reference collages are **not** used. A high-resolution/transparent logo should be
requested from the school before production.

## Build it

### Android Studio (recommended for Aditya)

1. Open the `android/` folder in Android Studio (JDK 17).
2. Let Gradle sync (downloads AGP 8.7.3, Kotlin 2.0.21, Compose libraries).
3. Run the `app` configuration on a device/emulator (Android 10+), or
   Build → Build APK(s) for a debug APK.

Command line (normal machine with network):

```bash
cd android
./gradlew assembleDebug testDebugUnitTest
# APK: app/build/outputs/apk/debug/app-debug.apk
```

### Toolchain used to build/verify this slice

Installed under `~/workspace/.android-toolchain/` (persistent, outside the project):

- Eclipse Temurin JDK **17.0.21.1**
- Android SDK: platform **android-35**, build-tools **35.0.0**, platform-tools (adb)
- Gradle **8.9**, Android Gradle Plugin **8.7.3**, Kotlin **2.0.21**,
  Compose UI **1.7.6** / Material3 **1.3.1** (Compose BOM 2024.12.01 values),
  activity-compose 1.9.3, minSdk 29, targetSdk 35
- Package/applicationId `in.msdpublicschool.portal` — **placeholder**, confirm with
  the school before any store release.

Note on this VM: the JDK cannot open direct TCP connections here (including Gradle's
localhost daemon socket and Maven downloads), so dependencies were fetched through the
approved HTTP proxy into a local Maven repository
(`~/workspace/.android-toolchain/local-maven`) and Gradle was run in-process, offline
(`gradle-local.sh`). The project also declares Google/Maven Central, so on a normal
machine it builds online with no local repo. `local.properties` (SDK path) is
machine-specific and excluded from the zip.

## Verification

See the delivery report for exact commands/results. In short: `assembleDebug` and
`testDebugUnitTest` (token-parity + synthetic-data consistency tests) were run against
the toolchain above; the web preview was click-tested headlessly (DOM) — it has not
been eyeballed in a real browser or run on a physical Android device yet.

## Known gaps / next milestone

- Not run on a physical device or emulator; motion/glass performance unproven on
  modest hardware (opaque fallback exists via More → Glass navigation).
- ~~No backend/auth/admin console yet~~ — **M2 delivered**; ~~M3 workflows wired
  to the API~~ — **M3 delivered** (backend step 1, Android step 3 below).
- Hindi localisation, screenshot baselines, and accessibility audit are planned
  hardening, not in this slice.
- School decisions still needed before any production behaviour: hi-res logo, identity
  policy, fee/payment policy + gateway, privacy/retention approvals (plan §10).

### Exact verification run for this delivery (21 Dec 2026)

- `gradle-local.sh assembleDebug :app:compileDebugUnitTestKotlin
  :core:designsystem:compileDebugUnitTestKotlin` → **BUILD SUCCESSFUL**
  (68 actionable tasks). Equivalent on a normal machine:
  `./gradlew assembleDebug testDebugUnitTest`.
- Unit tests executed directly with JUnitCore (the Gradle test-executor fork is
  blocked by this VM's TCP policy): `DemoDataTest` (5 tests: attendance %, fee
  totals, result %, homework counts, ₹ formatting) + `TokenParityTest` (3 tests:
  light/dark token values, motion scales) → **OK (8 tests)**.
- APK: `app-debug.apk`, 54 MB debug build (material-icons-extended, no shrinking;
  a release build with R8 will be far smaller). `aapt dump badging` confirms
  package `in.msdpublicschool.portal`, versionName `0.1.0-demo`, minSdk 29,
  targetSdk 35, label "MSD Portal (Demo)".
- Web preview: click-tested headlessly with jsdom (full flow, child switch,
  dark-mode toggle, nav labels); logo byte-identical to the supplied asset
  (sha256 `13e2ab54…`). Not yet eyeballed in a real browser or on a physical
  Android device — do that before showing the school.

---

## M2 — Identity & admin core (backend + admin console)

Real backend and admin console on **synthetic seed data**. (The Android app was wired
to this API in M3 step 3 — see the last section.)

### Run it (zero-setup, SQLite)

```bash
# Terminal 1 — backend on http://localhost:8000  (docs at /docs, health at /health)
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m app.seed          # idempotent synthetic seed
.venv/bin/uvicorn app.main:app --reload --port 8000

# Terminal 2 — admin console on http://localhost:5173
cd admin-web
npm install
npm run dev
```

Or the whole stack with Postgres: `docker compose up --build` from this folder
(admin on :5173, API on :8000; compose syntax checked, not run — no Docker in the
build VM). `render.yaml` is a Render blueprint for backend + admin + Postgres,
**untested** (not deployed); after first deploy set admin `VITE_API_URL` to the
backend's real URL and redeploy admin.

### Demo accounts (synthetic, password `Demo@12345` for all)

| Identifier | Role | Notes |
|---|---|---|
| `admin@demo.msd` | school_admin | full M2 admin |
| `principal@demo.msd` | principal | read-only + audit |
| `accounts@demo.msd` | accounts | dashboard/students read only; writes denied |
| `teacher@demo.msd` | teacher | VIII-A Mathematics + class teacher |
| `teacher2@demo.msd` | teacher | V-B only |
| `guardian@demo.msd` | guardian | 2 children (VIII-A + V-B) |
| `guardian2@demo.msd` | guardian | 1 child (VIII-B) |
| `student@demo.msd` | student | self only |

Seed: grades V/VIII, sections V-B/VIII-A/VIII-B, 5 subjects, 12 students, guardian
links, teacher assignments, published timetable v1. Seed is idempotent; startup
seeding only when `MSD_SEED_DEMO=true`.

### What's real in M2

- **Auth:** admin-created accounts start `pending_activation`; one-time activation
  token (72h, hashed at rest, shown to admin once — no email/SMS adapter yet) sets
  the password (Argon2id). Login with generic errors + rate limiting, 30-min JWT
  access, rotating 7-day refresh (reuse revokes all sessions), logout/revoke/disable
  enforced server-side, role switching only to granted roles. No self-registration;
  guardians cannot self-link.
- **Authorisation on every endpoint:** school_admin full; principal read-only + audit;
  accounts read-only dashboard/students (all writes 403); teacher assigned sections
  only; guardian actively-linked children only; student self only; tampered/cross-school
  IDs 404. Proven by the authz-matrix tests below.
- **Admin:** dashboard counts from DB, people lists/search/create/invite/disable,
  guardian-link management (relationship, can_pay/can_pickup, active/inactive),
  CSV student import with dry-run error report → commit (idempotent re-import,
  never overwrites), academic setup CRUD, teacher assignments, timetable draft →
  publish with section/teacher/room conflict detection (409), audit log.
- **Admin web:** login (role-aware), dashboard, students/guardians/staff, CSV import
  UI, academic setup, timetable grid + publish, audit view — all wired to the API
  with loading/empty/error states. Attendance/Notices (M3) and Fees (M5) are
  labelled disabled in the sidebar.

### Environment variables

| Variable | Where | Required? | Dev default |
|---|---|---|---|
| `DATABASE_URL` | backend | No (local) | SQLite `./msd_dev.db`; set `postgresql://…` for Postgres |
| `JWT_SECRET` | backend | **Yes outside local** | dev placeholder — must change |
| `ACCESS_TOKEN_MINUTES` | backend | No | `30` |
| `REFRESH_TOKEN_DAYS` | backend | No | `7` |
| `ACTIVATION_TOKEN_HOURS` | backend | No | `72` |
| `CORS_ORIGINS` | backend | No | `http://localhost:5173` |
| `MSD_SEED_DEMO` | backend | No | `false` (seed synthetic demo on startup) |
| `VITE_API_URL` | admin-web (build time) | No | `http://localhost:8000` |

### M2 verification (21 Dec 2026)

- Backend: `cd backend && .venv/bin/python -m pytest tests -q` → **30 passed**
  (authz matrix: cross-child, inactive link, student peer, unassigned teacher,
  accounts/principal write denial, tampered IDs, revoked/rotated refresh,
  activation reuse/expiry, CSV dry-run/commit/idempotent, timetable conflicts…).
- Admin: `npm run build` → passes (45 modules, JS 210 kB / gzip 62 kB).
- Live integration smoke (real uvicorn, seeded temp SQLite): logins for
  admin/principal/accounts/guardian/teacher all 200 with correct roles; dashboard,
  students, guardians, staff, sections, subjects, timetable, guardian-links and
  audit endpoints 200 with contract shapes; guardian children = exactly her 2;
  CSV dry-run correctly flagged 1 ok / 1 duplicate.

### M2 honest gaps

- Postgres path implemented (psycopg, Alembic initial migration verified on SQLite)
  but **not yet run against a real Postgres**; docker-compose/render.yaml untested.
- No MFA yet; rate limiter is in-memory (single instance); activation tokens are
  handed to the admin (email/SMS adapters pending school approval).
- Admin web: no silent token refresh (re-login on expiry), no edit-in-place forms
  for PATCH resources, no teacher-assignment screen yet (API exists), desktop-first.
- ~~Android app still uses synthetic in-app data~~ — wired to the API in M3 step 3.

---

## M3 step 1 — Attendance, notices, calendar, dashboards (backend only)

Backend milestone M3 step 1 is delivered in `backend/` (Android wiring followed in
M3 step 3, below). Full endpoint
shapes, authz matrix and error cases: **`docs/M3_API_CONTRACT.md`** — admin and
Android steps build against that contract.

### What's real in M3 step 1

- **Attendance (TCH-04/ADM-04):** one register per section+date,
  `draft → submitted → locked`; bulk mark-all-present with per-student
  exceptions, draft save, submit blocked (`422` + unmarked list) until every
  enrolled student is marked, idempotent re-submit, admin lock, admin
  unlock/correction after submit/lock with mandatory reason and audited
  before/after. Reads: student own, guardian actively-linked child, teacher
  assigned-section summary + pending list, admin/principal overview by date.
  Accounts has no attendance access. Summary % = (present+late)/total over
  submitted/locked days, explicit `null` before any submitted day.
  Lock-window policy is undecided (PRD §16): **manual admin lock by default**
  (`ATTENDANCE_LOCK_AFTER_HOURS=0`; `>0` enables lazy auto-lock).
- **Absence notifications + in-app inbox:** submitting marks absent students'
  actively-linked guardians **and** the student account with a real in-app
  notification (dedupe keys make re-submit/unlock-resubmit safe). Notice and
  calendar publishes also notify their primary audience. List/unread-count/
  mark-read/mark-all-read endpoints. **Push/SMS remain disabled labelled
  adapters** — every notification carries `delivery_status:"push_disabled"`;
  nothing pretends a push was sent.
- **Notices (ADM-07/COMMON-02):** audience-scoped (whole school / grade /
  section / role), draft → publish, pinned, scheduled `publish_at`, expiry,
  per-user read + acknowledge. School admin publishes to any audience;
  **teachers may publish only to their own assigned sections** (enforced:
  other audiences 403, unassigned section 404). Principal read-only.
  Inbox resolves audience from active role + enrollments + active guardian
  links; expired/scheduled notices are excluded from inboxes.
- **Calendar:** audience-scoped events, admin CRUD (principal read-only),
  date-range listing for every role in scope, drafts admin/principal-only.
- **Role dashboards:** `GET /v1/dashboard` shape by active role — student
  (attendance summary, today's published-timetable periods, unread/latest
  notices, upcoming events), guardian (per linked child), teacher (assigned
  sections, pending attendance today, today's timetable), school_admin
  (M2 counts + attendance submitted/pending today, notices, events),
  principal read-only variant, accounts minimal. All aggregates from the DB;
  missing data is explicit `null`/empty.
- **Seed (synthetic, idempotent):** past 10 school days of submitted
  attendance for all seeded sections (deterministic mostly-present pattern),
  today's VIII-A register left as an unsubmitted draft so pending is
  non-empty, 4 published notices + 1 draft, 4 upcoming calendar events.
  Re-running the seed creates no duplicates and backfills no notifications.
- **Migration:** Alembic `0002` adds the six M3 tables (attendance sessions/
  records, notifications, notices, notice reads, calendar events);
  `create_all` still works for SQLite dev/tests as in M2.

### M3 step 1 verification

- Backend: `cd backend && .venv/bin/python -m pytest tests -q` →
  **44 passed** (30 M2 + 14 new in `tests/test_m3.py`: lifecycle
  draft→bulk→submit→lock, unmarked validation, idempotent re-submit with no
  duplicate notifications, linked-guardian-only absence alerts, authz matrix
  incl. unassigned teacher / other child / inactive link / peer / accounts /
  principal-write denial, admin unlock/correction + audit, summary %
  arithmetic + null, notice audience matrix + read/ack + teacher section
  scope, calendar scoping/range/CRUD, dashboards per role, seed idempotency).
- Seed run twice on a temp DB: identical counts, no duplicates. Live uvicorn
  smoke: teacher login, dashboard, attendance pending (see delivery report).

### M3 step 1 honest gaps

- No push/SMS/email provider, device tokens or delivery receipts — in-app
  inbox only, labelled `push_disabled`.
- Scheduled notices become inbox-visible at `publish_at` but send no
  notification then (no scheduler/worker yet).
- No leave applications, correction *requests* (admin corrects directly),
  substitute-teacher grants, offline draft sync, attendance export, notice
  attachments or recipient-count preview yet.
- ~~Android not yet wired to the M3 endpoints~~ — done in M3 step 3 (below).
- Postgres still implemented-but-unproven against a real server (as in M2);
  migration `0002` verified on SQLite.

---

## M3 step 3 — Android app wired to the API

The Android app (`android/`, versionName `0.3.0-m3`, label "MSD Portal (M3)") now talks
to the real backend. The synthetic in-app `DemoData` dashboards are deleted; every number
on screen comes from the API, and missing data shows an explicit unavailable state.

### Run the full stack

```bash
# Terminal 1 — backend (seed is idempotent, synthetic data)
cd backend
.venv/bin/python -m app.seed
.venv/bin/uvicorn app.main:app --port 8000
# Physical phone instead of emulator? Bind all interfaces:
# .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000

# Terminal 2 — admin console (optional) on http://localhost:5173
cd admin-web
npm install
npm run dev

# Terminal 3 — Android: open android/ in Android Studio and run, or:
cd android
./gradlew assembleDebug
# APK: app/build/outputs/apk/debug/app-debug.apk
```

**Server address in the app** (sign-in → *Server settings*, or More → *Server*; stored on
the device, default `http://10.0.2.2:8000`):

| Where the app runs | Server address | Notes |
|---|---|---|
| Android emulator | `http://10.0.2.2:8000` (default) | `10.0.2.2` is the emulator's alias for your computer |
| Physical phone | `http://<laptop-LAN-IP>:8000`, e.g. `http://192.168.1.10:8000` | Phone and laptop on the **same Wi-Fi**; backend started with `--host 0.0.0.0`; allow port 8000 through the laptop firewall if asked. Find the IP with `ip addr` (Linux) / `ipconfig` (Windows) |
| Production (future) | `https://…` | HTTPS required — see honest gaps |

**Demo accounts** (synthetic, password `Demo@12345` for all): `student@demo.msd`,
`guardian@demo.msd` (2 children), `teacher@demo.msd` (VIII-A), `teacher2@demo.msd` (V-B),
`admin@demo.msd`, `principal@demo.msd`, `accounts@demo.msd`.

### What's real in the Android app now

- **Sign-in:** identifier + password checked by `POST /v1/auth/login`; generic error on
  wrong credentials; server-unreachable shows a clear error with the server-address hint
  and retry — never a fake success. Session restores on launch; access-token expiry
  triggers one refresh-token rotation, then a session-expired sign-in prompt.
- **Role selection:** only server-granted roles appear (separate screen per UI spec, even
  for single-role accounts); switching calls `POST /v1/auth/switch-role`. Guardian is
  labelled "Parent". Admin/principal/accounts get their (read-only where applicable)
  dashboard shapes too.
- **Dashboards** from `GET /v1/dashboard`, cards interconnected: student (attendance %,
  today's timetable, unread notices, upcoming events), parent (child switcher from the
  linked-children payload, atomic per-child values), teacher (assigned sections, pending
  attendance today → tap straight into that register, today's lessons).
- **Notices inbox:** pinned/category/read-unread, tap for detail (marks read), acknowledge
  button when the notice requires it, refresh. **Notifications:** in-app inbox with
  mark-read / mark-all-read (push still disabled, labelled). **Calendar:** next 30 days.
- **Teacher attendance-taking:** pick section + date (prev/today/next), start or resume
  the register, 48dp P/A/L/Leave targets, mark-all-present, live counts, save draft,
  submit with server validation (unmarked students listed and highlighted). Success is
  claimed only on the server's response; offline/failure keeps the marks on screen
  labelled "not submitted" with retry. Submitted/locked registers are read-only.
- **Student/parent attendance:** summary % + counts + recent submitted days (parent: per
  selected child). No submitted days → "No data yet", never 0%/100%.
- **Offline cache:** last successful dashboard + notices are cached with a timestamp;
  on network failure they are shown behind an "Offline — showing saved data from …"
  banner with retry, never as fresh. Cache is per user+role and cleared on logout and
  role switch.
- **Honest not-yet states:** Fees = "Fees arrive in M5 — not enabled" (no amounts, pay
  button disabled, student view read-only); Academics/homework/results = "Coming in M4".
  Tabs: Home / Notices / Calendar / More (teacher: Home / Classes / Notices / More).
  More keeps theme System/Light/Dark, reduce-motion and glass toggles, server address,
  switch role (multi-role accounts), sign out (revokes the refresh token server-side),
  and the app version.
- **Implementation notes:** no new dependencies — `HttpURLConnection` + a small
  pure-Kotlin JSON layer (`Json.kt`; Android's `org.json` is stubbed in JVM unit tests
  and absent from the offline Maven repo, so it could not be unit-tested), coroutines
  already on the classpath via Compose, SharedPreferences for settings/tokens/cache.

### M3 Android verification (21 Dec 2026)

- `gradle-local.sh assembleDebug :app:compileDebugUnitTestKotlin
  :core:designsystem:compileDebugUnitTestKotlin` → **BUILD SUCCESSFUL** (68 tasks).
  Equivalent on a normal machine: `./gradlew assembleDebug testDebugUnitTest`.
- Unit tests via JUnitCore (Gradle test-executor fork is blocked by this VM's TCP
  policy): `ApiParsingTest` (11 tests: JSON parser/round-trip/garbage rejection,
  student/guardian/teacher dashboard parsing, null-percentage handling, register roster,
  error-envelope unmarked ids, base-URL normalisation, role labels) +
  `TokenParityTest` (3 tests) → **OK (14 tests)**.
- Live API smoke against a real seeded backend (throwaway SQLite DB, so demo data was
  not mutated): logins + dashboards/notices/notifications/calendar for all six roles;
  teacher register flow exactly as the app drives it (sessions list → detail →
  partial save-draft → submit `422` with unmarked ids → full save → submit `200` →
  idempotent re-submit → pending empties); notice read + acknowledge; notification
  mark-read/read-all (`delivery_status:"push_disabled"`); refresh rotation, old-refresh
  reuse rejected, ungranted switch-role `403`, logout revokes refresh.
- APK: `MSD_M3-debug.apk`, 55 MB debug build (material-icons-extended, no shrinking).
  `aapt dump badging`: package `in.msdpublicschool.portal`, versionCode 3,
  versionName `0.3.0-m3`, minSdk 29, targetSdk 35, label "MSD Portal (M3)",
  `INTERNET` permission.

### M3 Android honest gaps

- **Not run on an emulator or physical device** by the build team (none available in
  the build VM): UI rendering, glass/motion performance and the LAN-IP flow are
  unverified on hardware. First device run should check sign-in, each role's dashboard,
  and one full attendance submit.
- **Cleartext HTTP is for local development only.** Release config
  (`src/main/res/xml/network_security_config.xml`) permits cleartext only to
  `10.0.2.2`/`localhost`/`127.0.0.1`; the debug build additionally permits it anywhere
  (`src/debug/…`, never packaged into release) because Android cannot wildcard LAN
  ranges and a physical phone must reach the laptop's LAN IP. Production must serve
  the API over HTTPS.
- **Tokens in plain SharedPreferences.** Before production with real student data, move
  them to EncryptedSharedPreferences / Android Keystore-backed storage (noted in code).
- **No push notifications** (in-app inbox only, `push_disabled`), no offline draft sync
  (unsaved register marks live only on the register screen), no leave applications,
  homework/results (M4) or fees (M5) yet.
- Demo seed data is synthetic; the school logo is still the low-resolution
  white-background asset in a white tile (hi-res/transparent version needed).

---

## M4 step 1 — Homework, assessments, marks and report cards (backend only)

Backend milestone M4 step 1 is delivered in `backend/` (Android/admin wiring follows in
later steps). Full endpoint shapes, authz matrix, workflow states and decisions:
**`docs/M4_API_CONTRACT.md`** — admin and Android steps build against that contract.

### What's real in M4 step 1

- **Homework (TCH-05/STU-04/PAR-03):** teacher creates/publishes only for an assigned
  section+subject (admin any, principal read-only, accounts no access);
  `draft → published → archived`; per-student `pending|done` with server-computed
  overdue/late; `offline` (mark done) and `text` submission (versioned, server
  timestamp) types; teacher completion counts + per-student roster; guardian reads
  linked children's status and cannot submit for them. Publishing notifies section
  students + linked guardians in-app (`push_disabled`). **File attachments are a
  labelled disabled placeholder** (`attachments_status:"disabled_no_storage"`) — no
  object storage exists yet, nothing fakes an upload.
- **Assessments & marks (TCH-07/ADM-05):** configurable assessment types (admin-managed,
  seeded demo-labelled); teacher draft marks for assigned section+subject with
  validation `0..max_marks`, absent/exempt distinct from 0; workflow
  `draft → submitted → approved → published` as separate explicit steps (submit blocked
  `422` until every enrolled student has an entry); publication writes an **immutable
  snapshot**; corrections after publication are admin-only with mandatory reason, audit
  before/after, and a **new snapshot version** (prior versions readable by staff).
  Students/guardians see **only published** marks. Decision: principal stays read-only
  (M2/M3 convention) so **school_admin approves/publishes/corrects**, despite PRD §2
  naming principal/coordinator for publication approvals — documented in the contract
  for school confirmation.
- **Report card (STU-05/PAR-04):** per student per term JSON from published snapshots
  only — subject marks/%/grade with assessment breakdown, totals, overall %, grade from
  **configurable grade bands (seeded demo-labelled** `is_demo`, school scheme
  unconfirmed), attendance % from M3 records over the term window, explicit `null`s
  instead of fabricated zeros, absent/exempt excluded from denominators, and
  `rank:null` labelled unavailable (no public ranking per PRD). Suitable for printable
  HTML rendering; no PDF yet.
- **Dashboards:** `GET /v1/dashboard` extended backward-compatibly — student/guardian
  homework pending/overdue/done (per child) + latest published result %; teacher
  homework completion summary + assessment counts; admin/principal homework/assessment
  counts and approval/publication queues; accounts unchanged.
- **Seed (synthetic, idempotent):** Term 2, 3 demo assessment types, 7 demo grade
  bands, 6 homework items (pending/overdue/done/text/draft across VIII-A and V-B),
  7 assessments (5 published with snapshots incl. one absent, 1 draft, 1 submitted
  awaiting approval). Demo check: `student@demo.msd` report card 103/125 = 82.4%
  grade A (demo bands). No notifications backfilled.
- **Migration:** Alembic `0003` adds the eight M4 tables; API version `0.4.0-m4`.

### M4 step 1 verification

- Backend: `cd backend && .venv/bin/python -m pytest tests -q` →
  **57 passed** (44 M2+M3 + 13 new in `tests/test_m4.py`: homework lifecycle/publish
  notifications/done/overdue/archive, text submission + offline rejection, homework
  authz incl. unassigned teacher/other child/peer/accounts/principal, seeded states +
  dashboards, marks validation incl. absent≠0, workflow transitions incl. illegal
  ones, unpublished invisible to student/guardian, return flow, correction versioning
  + audit + snapshot immutability, report-card arithmetic incl. absent exclusion and
  grade-band edges, types/bands admin, seed idempotency).
- Seed run twice on a temp DB: identical counts, no duplicates. Alembic upgrade
  verified on a fresh DB and on an M3-stamped (0002) DB. Live uvicorn smoke against a
  temp seeded DB: teacher creates homework, student marks done, marks
  submit→approve→publish, report-card fetch, guardian cross-child denial
  (see delivery report).

### M4 step 1 honest gaps

- No file/photo homework attachments or submissions (no object storage), no teacher
  feedback/return/release flow on submissions, no rubric or scheduled publish.
- No report-card PDF/remarks/weightings/rank; grade bands and assessment types are
  demo-labelled until the school confirms policy; approval authority
  (principal vs admin) needs school confirmation.
- No student/guardian correction *requests* (admin corrects directly, audited).
- Android/admin UIs do not yet expose homework/results — backend API only in this step.
- Push/SMS/email remain disabled adapters; Postgres still implemented-but-unproven
  against a real server; migration `0003` verified on SQLite.


## M5 step 1 — Fees, invoices, payments and receipts (backend only)

Backend milestone M5 step 1 is delivered in `backend/` (Android/admin wiring follows in
later steps). Full endpoint shapes, authz matrix, money rules and decisions:
**`docs/M5_API_CONTRACT.md`** — admin and Android steps build against that contract.

### What's real in M5 step 1

- **Fee configuration (ADM-06):** fee heads + versioned fee structures per grade/term,
  managed by admin/**accounts** (principal read-only, teacher no fee access). Creating a
  structure supersedes the previous version; editing amounts after invoices exist is
  `409`. **Seeded amounts are demo-labelled** (`is_demo`) — the school fee policy is
  unconfirmed (PRD §16). **Late fee is off by default**, only when a structure configures
  a flat amount + grace days (snapshotted per invoice, assessed once lazily past grace);
  the seeded grade-VIII demo structure enables a demo-labelled one, grade V is off.
- **Invoices:** generated per student/section/grade for a term from the active structure,
  line items snapshot at generation, concessions (fixed/percentage, reason + audit,
  capped at balance) snapshot as negative lines. **Generation is idempotent** per
  student+term+structure version; a second open invoice from a new version is blocked
  unless explicitly allowed. States `unpaid/partially_paid/paid/waived/cancelled`,
  overdue derived from due date + balance; waive/cancel need reason + audit.
- **Payments ledger + receipts:** staff-recorded manual payments (cash/cheque/
  UPI-at-office/bank transfer) by accounts/admin — partial payments, **overpay guard
  `422`**, **idempotency keys** (replay returns the original, no duplicate allocation),
  reversal with reason + audit (never deleted, balance recomputed, receipt kept and
  marked void). Receipt numbers sequential per school/academic year
  (`RCPT-2026-27-0001…`). **All money is integer paise (INR).**
- **Online payment: disabled, honestly.** No gateway, no keys, no fake checkout:
  initiation (guardian with `can_pay` only) returns
  *"Online payment not enabled — school to choose provider"* and creates nothing.
  Settlement can only come from manual recording or a **signature-verified webhook**
  (HMAC scaffold; `PAYMENT_WEBHOOK_SECRET` unset = `503` disabled; event-id dedupe so a
  duplicate delivery allocates once with one receipt; tested with synthetic payloads).
  Never settled from a client callback.
- **Authz:** student fees read-only (STU-07, `can_pay:false`); guardian linked children
  only (cross-child `404`) with per-child `can_pay` exposed; accounts = finance operator;
  principal read-only; teacher `403` on every fee endpoint. Privileged actions audited.
- **Dashboards:** `GET /v1/dashboard` extended backward-compatibly — student/guardian
  dues summary (outstanding paise, next due, overdue count, per child), accounts
  collections-today + outstanding total (`read_only` now `false` for accounts),
  admin/principal finance summary; teacher unchanged with no fee keys.
- **Seed (synthetic, idempotent):** 3 demo fee heads, 2 demo structures (VIII ₹26,000,
  V ₹21,500, Term 2), invoices for all 12 students (paid/partial/concession/overdue
  mix), 4 manual payments with receipts, 1 demo concession. Demo check:
  `student@demo.msd` outstanding 1,600,000 paise; school outstanding 23,000,000 paise;
  collections today 1,000,000 paise. No notifications backfilled.
- **Migration:** Alembic `0004` adds the ten M5 tables; API version `0.5.0-m5`; new
  optional env `PAYMENT_WEBHOOK_SECRET` (unset = webhook disabled).

### M5 step 1 verification

- Backend: `cd backend && .venv/bin/python -m pytest tests -q` →
  **74 passed** (57 M2–M4 + 17 new in `tests/test_m5.py`: seeded states/dashboards,
  head/structure CRUD + versioning + snapshot immutability, generation idempotency +
  double-billing guard, manual payment partial/overpay/idempotency/receipt sequence,
  reversal restores balance + void receipt, concession percentage arithmetic/cap/revoke,
  waive/cancel rules, full authz matrix incl. teacher-403/cross-child-404/principal
  read-only, `can_pay` off, disabled online initiation, webhook
  disabled/bad-signature/settle-once/dedupe/pending-order/failed/overpay, odd-paise
  arithmetic, late-fee only-when-configured, seed idempotency, fee notifications).
- Seed run twice on a temp DB: identical counts (12 invoices, 4 payments, 4 receipts).
  Alembic `0004` verified on a fresh DB, on upgrade from `0003` (M5 tables dropped to
  simulate a real M4 DB), and downgrade/re-upgrade. Live uvicorn smoke against a temp
  seeded DB: accounts records a payment, guardian reads the receipt, student read-only,
  teacher `403`, online initiation disabled (see delivery report).

### M5 step 1 honest gaps

- **No real gateway** — provider/checkout/settlement/reconciliation owner are school
  decisions; webhook is a verified scaffold (synthetic payloads only), no reconciliation
  queue/report or settlement-file matching yet.
- No maker-checker on concessions/reversals/waivers (actor + reason + audit only), no
  refunds workflow, no installment plans, no receipt PDF (JSON is printable-ready), no
  fee reminders. Late fee is flat + lazily assessed, not scheduled accrual.
- Android/admin UIs do not yet expose fees — backend API only in this step.
- Push/SMS/email remain disabled adapters; Postgres still implemented-but-unproven
  against a real server; migration `0004` verified on SQLite.

## M6 — Hardening & pilot readiness (backend + admin-web; Android pending)

M6 hardens what M2–M5 built; it adds no new school-facing features and all
data remains synthetic. Full detail: **`docs/M6_HARDENING.md`** (security
review + threat model), **`docs/PILOT_CHECKLIST.md`** (staged rollout,
support/escalation runbook, PRD §14 release gate), and
**`docs/SCHOOL_DECISIONS.md`** (decisions only the school/owner can make).

- **Backend:** security headers (CSP/nosniff/frame-deny/referrer/
  permissions/COOP/CORP, HSTS in production, docs endpoints off in
  production), rate limiting on login/activation/refresh with
  `Retry-After`, validated request-IDs shared by envelope/audit/logs,
  structured JSON logging with secret/PII redaction, audit gaps closed
  (activation, failed login, refresh-token reuse, role switch), CORS
  tightening via `MSD_CORS_ORIGINS`, and production config validation
  (refuses weak `JWT_SECRET`, demo seeding, wildcard CORS or SQLite when
  `MSD_ENV=production`). API version `0.6.0-m6`.
- **Admin-web (0.6.0):** access token in memory only, refresh token in
  tab-scoped `sessionStorage` (no `localStorage`), session-expiry and
  login rate-limit handling, accessibility pass (skip link, landmarks,
  labels, modal focus trap, tab keyboard nav, contrast, focus outline),
  and nginx security headers (`admin-web/nginx.conf`).
- **Backup/restore:** `backend/scripts/backup.py` / `restore.py`
  (Postgres `pg_dump`/`pg_restore`, SQLite online backup; refuse
  overwrite without `--force`). Drill executed on synthetic SQLite:
  42 tables, 408 rows restored = 408 source, integrity ok.

### M6 verification

- Backend: **91 passed** (74 + 17 new hardening tests). Admin-web build
  and typecheck pass. Secret scan of changed files clean (placeholders
  only).

### M6 honest gaps

- **Android M6 hardening is not in this step** — Keystore token storage,
  cleartext restriction, release config and a 0.6.0-m6 APK are still
  pending; the current APK remains the M5 build (0.5.0-m5). Do not
  publish a v0.6.0-m6 release with the M5 APK.
- PostgreSQL still unproven against a real server (no Postgres/Docker
  in the build VM); SQLite evidence only, Postgres backup path untested.
- No MFA, no crash instrumentation, no CI, nothing deployed;
  `docker-compose.yml`/`render.yaml` untested on real hosts.
- Rate limits are per-instance; admin refresh token in `sessionStorage`
  remains XSS-readable (HttpOnly-cookie fix not done).
- Repo still public (owner's call to make private); not yet eyeballed
  on a physical device or in a real browser.

# MSD Public School Portal — Demo Slice (M0+M1) + M2 Identity & Admin Core

A demo slice of the MSD Public School Portal for showing the school: foundations (M0),
the design system and app shell (M1), and synthetic Student / Parent / Teacher dashboards.
Built from the supplied development package following the approved implementation plan
(`MSD_Implementation_Plan.md`): PRD governs behaviour, UI spec + design tokens govern
presentation, collages guide layout only.

> **Everything in this demo is synthetic.** All names, classes, marks, fees and notices are
> fictional and labelled DEMO in-app. There is no backend, no real sign-in, no payment,
> no push notification and no real student data in this build.

## What's here

```
msd-school-portal/
├── android/    Kotlin + Jetpack Compose app (minSdk 29, compile/target SDK 35)
│   ├── app/                  demo flow, dashboards, synthetic DemoData
│   └── core/designsystem/    tokens → typed Kotlin, theme, reusable components
├── preview/    static web preview (phone frame) of the same demo — open index.html
├── backend/    FastAPI API (M2): auth, roles, people, import, academics, timetable, audit
├── admin-web/  React/TS admin console (M2), wired to the backend
├── docs/       M2_API_CONTRACT.md — backend ⇄ admin contract
├── docker-compose.yml / render.yaml   local stack / Render blueprint (untested deploy)
└── README.md   this file
```

## Demo flow (for showing the school)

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
| Design tokens mapped 1:1 to typed Kotlin (light + dark), parity unit test | All people, classes, marks, fees, notices (`DemoData.kt`) |
| Reusable components: buttons, fields, cards, metric cards, list rows, status pills, chips, child context selector, floating glass bottom nav with opaque fallback, attendance ring | Sign-in accepts any ID/password; no account check, no network |
| Spring press/selection motion per tokens; Reduce motion toggle | Leave, PTM, attendance-taking, grading, homework creation: explanation dialogs, nothing submitted |
| Child switcher updates all parent values atomically; derived, consistent numbers (unit-tested) | Online payment: disabled button + explanation; no gateway |
| Dark mode, 48dp touch targets, TalkBack labels on key controls | Notifications badge is illustrative; no push |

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
- ~~No backend/auth/admin console yet~~ — **M2 delivered** (see below); M3 core
  workflows (attendance, notices, dashboards wired to API) are next.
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

Real backend and admin console on **synthetic seed data**. The Android demo above is
unchanged and not yet wired to this API (that is M3).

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
- Android app still uses synthetic in-app data; wiring it to this API is M3.

---

## M3 step 1 — Attendance, notices, calendar, dashboards (backend only)

Backend milestone M3 step 1 is delivered in `backend/` (admin-web and Android
wiring are later M3 steps; both still show their M2/demo states). Full endpoint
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
- Admin-web and Android are not yet wired to the M3 endpoints (next steps).
- Postgres still implemented-but-unproven against a real server (as in M2);
  migration `0002` verified on SQLite.

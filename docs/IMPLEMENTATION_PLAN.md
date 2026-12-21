# MSD Public School Portal — Implementation Plan

**Status:** For review — no production code written yet, per `DEVELOPMENT_AGENT_PROMPT.md` step 10
**Date:** 21 December 2026
**Sources read in full:** `README.md`, `DEVELOPMENT_AGENT_PROMPT.md`, `docs/MSD_School_Portal_PRD.md` (45 requirement IDs: AUTH/COMMON/STU/PAR/TCH/ADM), `docs/MSD_UI_UX_Design_Specification.md` (48 screens: A01–A05, S01–S11, P01–P16, T01–T16), `design/MSD_Android_Design_Tokens.json` (31 semantic colours, typography, spacing, glass recipes, 12 motion tokens), all three reference collages, and `assets/school-logo.webp`. The `.docx` PRD was checked against the `.md` (same content; the `.md` is canonical).

**Source precedence applied throughout:** PRD governs behaviour/permissions → UI spec + JSON tokens govern presentation/motion → collages guide layout/aesthetic only → supplied logo overrides every illustrative crest.

---

## 1. What we are building

Three deliverables, one system of record:

1. **Android app** (Kotlin + Jetpack Compose) — one app, three server-authorised roles: Student, Parent, Teacher.
2. **Backend API** (modular monolith) — the only authority for identity, permissions, attendance, marks, fees and notices. The app never decides what a user may see; it renders what the server authorises.
3. **Web admin console** (React/TypeScript) — Principal, School Admin, Accounts, Reception/Transport. Operationally required by the PRD (ADM-01…ADM-10) even though no mockup exists for it.

**Synthetic-first rule.** The PRD is "proposed for school approval" and §16 lists decisions only the school can make (fee policy, payment gateway, privacy/retention, identity policy…). None of that blocks development: we build and test against synthetic seed data, put policy-dependent behaviour behind server-side configuration/feature flags, and keep payment/SMS/live-data integrations behind adapters that stay **disabled and visibly labelled** until the school approves them. No real student data, no production credentials, no invented policies — ever.

**Out of scope for launch (PRD §15):** iOS, public rankings, student-to-student messaging, continuous GPS, payroll, admissions ERP, automated grading/AI decisions.

## 2. Package findings & discrepancy resolutions

Things found by actually inspecting the assets, resolved before they become bugs:

| # | Finding | Resolution |
|---|---|---|
| 1 | Official logo is **212×188 px, RGB with a white background** (not transparent). Placed directly on the navy splash/header it would show as a white rectangle, and it will pixelate above ~100dp. | Logo always sits inside a white rounded tile with clear space (never recoloured, redrawn or distorted). Splash/login use it at ≤104dp. **Request a high-resolution/transparent or vector version from the school before production** (already flagged in README). |
| 2 | Student collage shows a **"Pay Now"** button on student Fees; PRD STU-07 says student fees are read-only by default, payment permission is the parent's. | PRD wins: student Fees is read-only; Pay action renders only if the server grants that permission. |
| 3 | Parent collage merges role choice into the login screen; UI spec defines separate A02 Sign-in → A03 Role selection, and role is server-granted, not self-declared. | Spec wins: A02 → A03, showing only roles the account actually holds. |
| 4 | Teacher collage attendance uses tiny P/A/L circles; spec requires 48dp touch targets (T05). | Spec wins: labelled status selector per row, compact sheet on narrow screens. Speed comes from "Mark all present + review", not tiny targets. |
| 5 | Collage numbers are internally inconsistent (e.g. attendance counts vs %, fee totals vs line items) and names/dates are illustrative. | Nothing is hardcoded from collages. Every metric derives from backend records; missing data shows an explicit unavailable state. |
| 6 | Collages show a generated crest + campus photo. | Neither is used as an official asset. Splash uses navy + logo tile + school name; campus photo slot stays empty until the school supplies an approved photo. |
| 7 | No admin-console mockup exists. | Admin reuses the same semantic tokens (navy/gold, Roboto) in a desktop layout: 240dp sidebar, 64dp toolbar, dense accessible tables (UI spec §9). |

## 3. Architecture

```
┌─────────────────────────┐   ┌──────────────────────────┐
│ Android app (Compose)   │   │ Admin web (React/TS)     │
│ Student·Parent·Teacher  │   │ Principal·Admin·Accounts │
└───────────┬─────────────┘   └────────────┬─────────────┘
            │  HTTPS · REST /v1 · OpenAPI  │
            └──────────────┬───────────────┘
                ┌──────────▼───────────┐
                │ Backend modular      │──► PostgreSQL (authority)
                │ monolith (FastAPI)   │──► Object storage (private, signed URLs)
                │ authz on every       │──► Queue/workers (push, reports,
                │ request, audit log   │    scans, payment reconciliation)
                └──────────┬───────────┘──► Redis (cache/rate-limit only)
                           │
              Adapters (disabled until approved):
              FCM push · payment gateway · SMS/email
```

Non-negotiable invariants (from PRD §10–§13), enforced server-side and covered by tests:

- **Object-level authorisation on every request** — role + school + guardian-link/class/subject scope + object status. A tampered ID returns 403/404 without leaking existence.
- **Child/class context is atomic** — switching child masks old values immediately; no sibling data ever mixes, including in cache and deep links.
- **Success only from the server** — attendance, submissions, marks and payments show "confirmed/paid" only after authoritative acknowledgement. Offline drafts are labelled "Not submitted".
- **Payments:** server creates the order, hosted checkout only, settlement only via signed webhook + reconciliation, applied exactly once (idempotency keys), amounts in integer paise. A gateway redirect is never a receipt.
- **Marks:** draft → submit-for-review (frozen version) → approve → separate publish action → immutable snapshot + report card. Absent/exempt ≠ zero; unpublished is invisible.
- **Audit everything privileged** — actor, action, timestamp, target, reason, request ID; exports are themselves audited; no secrets or message bodies in logs.
- **Privacy by default** — opaque push payloads (no marks/fees/names on lock screen), private attachment buckets with expiring signed URLs, cache wiped on logout/role switch/revocation, no ad/analytics SDKs profiling children.

### Repository / module structure (monorepo)

```
msd-school-portal/
├── android/                  # Kotlin + Compose, Gradle version catalog
│   ├── app/                  # entry point, DI wiring, flavour config
│   ├── core/designsystem/    # tokens→typed Kotlin, theme, components, motion, glass
│   ├── core/network/         # typed API client, auth interceptor, error envelope
│   ├── core/data/            # repositories, Room cache, DataStore, sync queue
│   ├── core/common/          # result types, time/money formatting, test fakes
│   └── feature/              # auth · shell · student · parent · teacher ·
│                             # attendance · timetable · homework · results ·
│                             # finance · notices · calendar · services · profile
├── backend/                  # FastAPI modular monolith
│   ├── app/modules/          # identity · academics · attendance · assignments ·
│   │                         # exams · finance · communication · admin · audit
│   ├── app/core/             # authz, config, db, queue, storage, adapters
│   ├── migrations/           # Alembic
│   └── tests/                # unit · integration · authz-matrix · contract
├── admin-web/                # React + TypeScript + Vite
├── docs/                     # PRD, UI spec, this plan, ADRs, API contract
├── design/                   # tokens JSON (source), references, logo
└── .github/workflows/        # CI: build, test, lint, screenshot, security scan
```

Feature modules depend on `core/*` only; role-specific UI never leaks into the design system. Backend modules share one database but own their tables/services; cross-module calls go through service interfaces, not table joins, so a module can be split later without a rewrite.

## 4. Technology & dependency choices

Versions are pinned in a Gradle version catalog / lockfiles at scaffold time from the then-current **stable** releases (no alphas in production paths); the choices below are the commitment, exact patch versions are not.

| Layer | Choice | Why |
|---|---|---|
| Android language/UI | Kotlin, Jetpack Compose, Material 3 foundations + custom MSD design system | PRD-mandated; one codebase for 3 roles; min SDK 29 (Android 10), target = latest stable at release |
| Navigation/state | Navigation Compose, ViewModel, Coroutines/Flow, unidirectional data flow | Per-tab back stacks, predictable Back, testable state |
| DI | Hilt | Standard, compile-time checked |
| Local storage | Room (scoped offline cache), DataStore (non-secret prefs), Android Keystore for credential material | Offline read + drafts; secrets never in plain storage |
| Network | Retrofit + OkHttp, kotlinx.serialization | Typed client generated/checked against OpenAPI contract |
| Images/files | Coil; system photo/file pickers | Logo/avatars/attachments with permission prompts only when needed |
| Background | WorkManager | Sync queue retries with network constraints |
| Push | Firebase Cloud Messaging (adapter) | PRD-proposed; opaque payloads; disabled until school provides Firebase project |
| Backend | Python + FastAPI, SQLAlchemy 2, Alembic, Pydantic | Matches the PRD baseline and existing team strength (SalesPilot); OpenAPI for free |
| Database | PostgreSQL | Relational authority; unique constraints carry the invariants |
| Queue/cache | Redis + worker (RQ/Celery-class) | Notifications, report generation, attachment scans, reconciliation; Redis never authoritative |
| Object storage | S3-compatible private bucket, signed URLs | Attachments, report cards, receipts |
| Admin web | React + TypeScript + Vite + Tailwind | Existing team stack; keyboard-friendly dense forms/tables |
| Payments | Hosted-checkout adapter (Razorpay-ready interface) | India/INR/UPI reality; **provider choice is the school's** — adapter stays disabled until then |
| Testing (Android) | JUnit, Turbine, Compose UI tests, Roborazzi/Paparazzi screenshots, Macrobenchmark | See §8 |
| Testing (backend) | pytest, Testcontainers (real PostgreSQL), contract tests vs OpenAPI | Authz matrix runs against a real DB, not mocks |
| CI | GitHub Actions | Build + unit + integration + lint + screenshot + dependency scan on every PR |

**Toolchain reality check:** this workspace VM currently has **no JDK/Android SDK**, so an APK cannot be compiled here today. M0 therefore includes either (a) installing JDK 17 + Android command-line tools in the VM so I can build/test headlessly and hand over APKs, or (b) delivering the project as a zip/repo for Android Studio on your Ubuntu machine, where you build and send screenshots — your usual rhythm. Option (a) is preferred: it lets me verify compilation and run tests before every handoff. Backend and admin web run here already (Python/Node present).

## 5. Design-system implementation (before any feature screen)

Per DEVELOPMENT_AGENT_PROMPT step 5 and UI spec §0, the shell and components come first; screens are then assembled, not individually styled.

1. **Token pipeline.** `MSD_Android_Design_Tokens.json` is the source; a small validated codegen step (or hand-checked typed constants with a token-parity test) produces Kotlin `MsdColors` (light/dark), `MsdTypography`, `MsdSpacing`, `MsdShapes`, `MsdMotion`. No screen-local hex/dp literals — lint/review enforces semantic tokens only. Gold is never small text on white (`accentText` instead); `onPrimary` dark text on gold CTAs.
2. **Components** (UI spec §3): Primary/Secondary/Danger buttons, IconButton, Field/Select/Search, Card, MetricCard, ListRow, StatusPill, Chip, SegmentedControl, ContextSelector (child/class), Calendar, AttendanceRing, ProgressBar, Table, AttachmentRow, EmptyState, Snackbar, Dialog, BottomSheet, Shimmer, Badge, FilterBar, floating glass bottom nav + tablet rail. Each ships with previews for default/loading/error/empty/disabled/unauthorised, dark mode, reduced motion and 1.3×/2.0× font scale.
3. **Glass, honestly.** Glass only on nav, context selector, menus and transient sheets; content cards, fee tables, attendance rows and forms stay opaque. Implementation starts with the specified tint/highlight/stroke recipe over a safe backdrop; live backdrop blur is added only where it benchmarks cleanly on a modest device, with an identical-geometry opaque fallback for low-end/battery-saver/reduced-effects. Protected text is never sampled into a glass surface.
4. **Motion.** The 12 tokens map to Compose tween/spring specs (`springPress` 0.78/650, `springSelection` 0.82/420, `springCard` 0.78/280, `springSheet` 0.86/340, `springNoOvershoot` for errors/destructive). Press scales 0.97/0.985, nav indicator glide, sheet drag 1:1 with velocity settle, attendance ring draws once (number visible immediately), no bounce on payment/error. A single app-level motion preference (system animator scale + in-app Reduce motion) swaps springs/displacement/shimmer for instant or ≤100ms fade.
5. **Accessibility as a gate, not a polish step:** 48dp targets, TalkBack labels/order, contrast measured on the final composite (4.5:1 normal text, 3:1 large/boundaries), status never colour-only, charts always paired with numbers + accessible summary, English first with Hindi-ready string resources and Devanagari fallback.
6. **Screenshot baselines** at 390×844 and 320×740dp, tablet 800×1200, landscape, light/dark, font scales — compared against the collages for layout direction, never for fictional data or phone-frame pixel art.

## 6. Backend, API & data plan

- **Data model** follows PRD §12 exactly: Identity (School, User, RoleGrant, Session, Student, Guardian, GuardianStudentLink, Teacher, StaffAssignment), Academic, Learning, Exams, Finance, Communication, Operations (AuditEvent, DeviceToken, FeatureFlag, ExportJob, SyncMutation). Every record: UUID, `school_id`, lifecycle status, server timestamps; workflow records carry version/ETag for optimistic concurrency. Money in paise (integers). Immutable snapshots for result publications and receipts.
- **API:** versioned REST `/v1`, OpenAPI schema as the contract; representative endpoints per PRD §12, completed per module during its milestone. Standard error envelope (`code`, safe message, field errors, request ID, retryability); cursor pagination; UTC timestamps displayed in Asia/Kolkata; idempotency keys on attendance submit, payment orders, sync mutations.
- **Auth:** invitation/temporary-credential activation (no public student self-registration, no guardian self-linking by admission number), short-lived access tokens + rotating refresh with revocation, generic login errors, rate limits, MFA for privileged admin/finance accounts, re-authentication for sensitive actions.
- **Offline/sync:** read-only cache (timetable, notices, published homework, permitted records) with TTL + "last synced" labels; attendance/submission drafts queue with client mutation IDs and reconcile explicitly on conflict; financial settlement and result publication are never queued offline.
- **Files:** initiate → signed upload → type/size validation + malware scan quarantine → private download via expiring signed URL. Expired/unauthorised downloads never serve cached protected previews.
- **Notifications:** in-app inbox is the record; push is only an alert via outbox with bounded retries; mandatory-notice acknowledgement is explicit and is not treated as consent.
- **Admin console modules** mirror ADM-01…ADM-10: identity/enrollment with CSV dry-run + duplicate review (never overwrite on ambiguous match), academic setup, timetable publish versions, attendance oversight, exam/result publication, finance with maker-checker on concessions/refunds, audience-scoped notices with recipient-count preview, reporting/audit, governance/retention.

## 7. Milestones

Estimates are solo-developer-with-AI-assistance **dev-weeks**, labelled as estimates, assuming synthetic data and no waiting on school decisions. Each milestone ends with a runnable build + tests, not slides.

| Milestone | Scope (PRD phase) | Screens / requirements | Exit criteria |
|---|---|---|---|
| **M0 — Foundations** (Phase 0) | Repo + CI, toolchain decision (§4), token pipeline, environments (dev/staging), synthetic seed generator, ADR log, discrepancy log (§2) | — | Empty app + backend + admin shells build in CI; seed data loads; plan reviewed |
| **M1 — Design system & shell** | Tokens, theme (light/dark), all §3 components, glass nav/rail, motion system, auth screens, role shell with per-tab stacks, settings (theme/motion/effects/language) | A01–A05, S01/P01/T01 shells | Component previews + screenshot baselines pass; TalkBack + font-scale checks; reduced-motion verified |
| **M2 — Identity & admin core** (Phase 1a) | Backend auth, roles/grants, guardian links, enrollment/import, academic setup, timetable; admin console identity + setup + timetable | ADM-01/02/03, AUTH-01/02, COMMON-01 | Authz-matrix tests green (cross-child, unassigned teacher, tampered IDs); CSV dry-run import works |
| **M3 — Core connected school** (Phase 1b) | Attendance lifecycle, notices/inbox, calendar, dashboards wired to real API, offline read cache, push pipeline (adapter), support tickets, audit | S01–S04, S08–S10, P01/P02/P08/P09/P13/P15, T01–T06, T15; STU/PAR/TCH P0 core, ADM-04/07/09 | Pilot-ready: teacher submits attendance <60s for 40 students; absence alerts flow; offline drafts never claim submission |
| **M4 — Academics** (Phase 2a) | Homework lifecycle + submissions + review/release, marks entry/review/publish, report-card PDF, progress views | S05–S07, P06/P07, T07–T11; ADM-05 | Draft marks invisible to students/parents; publication snapshot + correction versioning proven |
| **M5 — Finance** (Phase 2b) | Fee plans/invoices, parent checkout via adapter (test mode), webhook reconciliation, receipts, refunds/adjustments, accounts console | S03, P03–P05; PAR-05, ADM-06 | Duplicate webhook = one allocation + one receipt; no settled state from redirect; maker-checker enforced |
| **M6 — Hardening & pilot** | Performance/accessibility passes, security review + threat model, backup/restore drill, staged rollout, support/escalation runbook, pilot cohort | All P0 | PRD §14 release gate: no critical/high authz or finance defects; crash-free ≥99.5% target instrumentation; school sign-off on policy/content |
| **M7 — Engagement & services** (Phase 3, P1) | PTM booking, structured parent–teacher messaging, resources, class analytics, staff leave, transport/library/certificates, Hindi localisation, SMS/email fallback | P10–P12/P14/P16, S11, T12–T14/T16 | Each module behind school-approved flag; safeguarding review for messaging |
| Later (P2) | Multi-school, biometric unlock, ERP integration, approved AI drafting aids | — | Separate discovery + approval; never automated grading/profiling |

Rough total for P0 (M0–M6): **~14–22 dev-weeks**. That is the honest scale of the PRD — it is a real school system, not a demo app. A thinner "showable slice" (M0–M1 + M3 dashboards on synthetic data) can exist in ~4–6 weeks if a stakeholder demo is needed before the full build.

## 8. Test strategy

| Layer | What is proven | Tooling |
|---|---|---|
| Unit (Android + backend) | Token parity, money/attendance/grade calculations, state machines (attendance, homework, marks, payment, leave, PTM), motion-preference mapping | JUnit/Turbine, pytest |
| Authorisation matrix | Every endpoint × every role × scope (own child / other child / assigned class / unassigned / inactive link / transferred staff) — the PRD §14 QA scenarios as executable tests | pytest + Testcontainers PostgreSQL |
| Integration | Attendance submit idempotency + lock/correction, payment webhook replay, PTM slot collision → 409, offline draft sync conflict, notice audience resolution | pytest, API contract tests vs OpenAPI |
| UI / screenshot | All 48 screens × states (loading/empty/error/offline/unauthorised), light/dark, font scale, 320dp + tablet + landscape | Compose UI tests, Roborazzi/Paparazzi |
| Accessibility | TalkBack order/labels, contrast on composites, 48dp targets, reduced motion preserves every action | Compose semantics tests + manual device pass |
| Performance | 60fps on a modest physical device, P95 tap-to-feedback <100ms, dashboard cached state <2s, attendance-burst/report-release/fee-due load | Macrobenchmark, frame-timing capture, backend load test |
| Security | Dependency scanning, secret scanning, upload quarantine, signed-URL expiry, session revocation clearing cache, log redaction | CI scanners + targeted tests |
| Release | Backup restore drill, payment reconciliation drill, staged rollout + rollback rehearsal | Runbooks, staging environment |

No milestone is "done" on a green build alone: its exit criteria above plus the PRD definition of done (authorised end-to-end journey, error/offline states, valid audit records, accessibility checks, stakeholder acceptance where applicable).

## 9. Environments, credentials & configuration (stated up front)

Nothing below is needed to start M0–M3 on synthetic data. Every value is entered by you in the host/console or secure flow — never pasted into chat, never committed to the repo.

| Item | Needed for | Required / optional | Without it |
|---|---|---|---|
| GitHub repo (private) | Code, CI, handoff | Required for M0 | Work stays as local zips; no CI |
| JDK 17 + Android SDK (VM install or your Android Studio) | Compiling/testing the app | Required for M0 | Code can be written but not compiled/verified |
| PostgreSQL + Redis (dev/staging hosts) | Backend | Required from M2 | Backend runs only on local containers |
| Object-storage bucket + keys (S3-compatible) | Attachments, report cards, receipts | Required from M4 | File features use local disk in dev only |
| Firebase project (`google-services.json`, FCM server key) | Push notifications | Optional until pilot | In-app inbox works; no push alerts |
| Payment gateway account + webhook secret (school-owned) | Live fee payment | Optional until school approves (M5 test mode first) | Fees viewable; Pay stays disabled and labelled |
| SMS/email provider keys | Fallback notifications | Optional (P1) | In-app + push only |
| Release signing keystore + Play Console account | Distribution | Required only at M6 | Debug/internal APKs only |
| Domain + TLS for API/admin | Production hosting | Required only at M6 | Staging URLs only |
| App secrets (`DATABASE_URL`, `REDIS_URL`, JWT signing keys, storage keys) | Backend runtime | Generated/entered per environment | — (safe defaults generated for dev) |

Android package name proposed: `in.msdpublicschool.portal` — a placeholder to confirm with the school before any store submission; changing it later is free until first release, painful after.

## 10. Open decisions

**Block production, not development** (defaults used with synthetic data until the school answers; PRD §16): official name/address/contact and hi-res logo + campus photo; identity/enrollment + guardian-verification policy; academic year, grade scale/weightings, attendance denominator/late/leave/lock rules, report-card template; existing ERP/SIS and whether this is system-of-record or integration layer; fee heads, partial payments, late fees, concessions/refunds, gateway + settlement owner; which P1 modules are in the first rollout; privacy/retention/safeguarding approvals and sign-off owners (principal, academic office, accounts, IT/security, parent pilot).

**Decisions needed from you at plan review** (small, but they shape M0):

1. Toolchain: install JDK/Android SDK in my VM so I build + test APKs headlessly (recommended), or zip-for-Android-Studio handoffs?
2. Repo: create a private GitHub repo for this (name?), or keep local until M1 is showable?
3. Pace/scope: full P0 path (M0→M6), or demo slice first (M0–M1 + synthetic dashboards) to show the school before committing to the full build?
4. Backend/admin stack as proposed (FastAPI + React/TS/Vite), or a different preference?

## 11. Risks & mitigations

- **Scope size vs solo capacity** — phased milestones each end runnable; P1/P2 gated; demo slice available early.
- **School decisions arriving late** — configuration + feature flags + adapters; synthetic data; nothing policy-dependent hardcoded.
- **Child-data privacy incident** — authz matrix as executable tests, least-privilege admin, opaque push, audit, no third-party profiling SDKs, security review before pilot.
- **Payment correctness** — hosted checkout, webhook-only settlement, idempotency, reconciliation drill, maker-checker; test mode until school-owned gateway exists.
- **Glass/motion hurting low-end devices** — opaque fallback with identical geometry, effects-quality setting, benchmark on modest hardware before enabling live blur.
- **Logo/brand assets** — white-tile treatment now; hi-res/transparent asset requested before production; no invented crest/photo.
- **Offline conflicts** (two teachers, one class) — roster versioning, transactional submit, explicit conflict state, correction workflow after lock.

## 12. Immediate next step on approval

M0, in order: (1) confirm the four decisions in §10; (2) scaffold monorepo + CI + version catalogs; (3) token pipeline with parity test; (4) synthetic seed generator (school, classes, students, guardians, teachers, timetable, notices — clearly fictional); (5) empty-but-building Android/backend/admin shells; (6) first screenshot baseline of splash/sign-in with the real logo in its white tile. Then M1 design system, with a build + screenshots for your review at each milestone boundary.

---

*Plan prepared from the supplied development package only. No app, backend, animation or integration described here exists yet; estimates and proposed values require validation on physical devices and school approval before production.*

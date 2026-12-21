# MSD School Portal — Admin Web (M5)

Desktop admin console for school staff, built against
[`../docs/M2_API_CONTRACT.md`](../docs/M2_API_CONTRACT.md), M3, M4 and M5 contracts in `../docs/`. React + TypeScript +
Vite + Tailwind, small hand-rolled components (no UI kit). **Synthetic/demo
data only** — no real student records, no secrets in this app.

## Run

Prerequisite: the M2 backend running (default `http://localhost:8000`).

```bash
cd admin-web
npm install
npm run dev        # http://localhost:5173
```

Production build / checks:

```bash
npm run build      # tsc -b && vite build  → dist/
npm run preview    # serve the built dist/ locally
npm run typecheck  # types only
```

## Configuration

| Env var        | Default                 | Meaning                                                                 |
| -------------- | ----------------------- | ----------------------------------------------------------------------- |
| `VITE_API_URL` | `http://localhost:8000` | Backend base URL. The app calls `${VITE_API_URL}/v1/...` — do **not** add `/v1` yourself. |

Copy `.env.example` to `.env.local` to override, e.g. when the backend runs on
another host/port. Vite reads env at startup/build time, so restart `npm run
dev` (or rebuild) after changing it.

Auth: the Bearer access token (plus refresh token and user profile) is kept in
`localStorage`. Any `401` clears the session and returns to the login screen.
Sign-out calls `POST /v1/auth/logout` (best effort) and clears local state.

## Demo accounts (seeded, synthetic)

Password for all: `Demo@12345`. The login screen lists these and fills the
form on click.

| Identifier             | Role         | Console access                                   |
| ---------------------- | ------------ | ------------------------------------------------ |
| `admin@demo.msd`       | school_admin | Full read/write                                  |
| `principal@demo.msd`   | principal    | Read-only everywhere + audit log                 |
| `accounts@demo.msd`    | accounts     | Finance operator: full Fees console (lands there on sign-in); read-only students/dashboard; academics/attendance hidden (403) |
| `teacher@demo.msd`     | teacher      | No console — "admin console is for school staff" notice |
| `guardian@demo.msd`    | guardian     | No console (same notice)                         |
| `student@demo.msd`     | student      | No console (same notice)                         |

Users holding several roles get a "Act as …" switcher in the top bar
(`POST /v1/auth/switch-role`); write actions appear only while acting as
School Admin.

## Screens

- **Login** — identifier + password, generic error, seeded demo-account hint box.
- **Dashboard** — live counts from `GET /admin/dashboard` (students, guardians,
  staff, sections, subjects, pending invites) + timetable status/version.
- **Students** — search + section filter, table (name, admission, grade/section,
  identifier, account status), create form (`POST /admin/people` kind=student,
  section select from academics), one-time copyable activation-token panel,
  row actions: invite/re-issue, disable/enable, revoke sessions (confirmed).
- **Guardians** — search/table (children count, status), create guardian,
  per-guardian child-link management: list links, add link (student,
  relationship, can-pay/can-pick-up), toggle permissions and
  activate/deactivate via `PATCH /admin/guardian-links/{id}`.
- **Staff** — table (roles, assignments count, status), create with role
  checkboxes (teacher / school_admin / principal / accounts), same row actions.
- **CSV Import** — paste or upload `.csv`, sample CSV, **Dry run** (summary +
  per-row ok/duplicate/error table, no writes), **Commit** enabled only after a
  dry run of the current text; result shows created/skipped. Re-importing the
  same CSV creates 0 new (idempotent) — stated in the UI.
- **Academic Setup** — tabs for Academic years, Terms, Grades, Sections,
  Subjects: list + create form each; section rows show the grade name joined
  client-side from the grades list.
- **Timetable** — section selector, Mon–Sat grouped period tables, version +
  status, add-period form (subject/teacher selects from the API, day, period,
  start/end, room) with `409` slot conflicts surfaced explicitly, delete
  period (confirmed), **Publish** (confirmed).
- **Audit Log** — time/actor/action/target from `GET /admin/audit`, limit
  selector; `403` (e.g. Accounts) renders a clear "not available for your
  role" state instead of an error.

M3 added **Attendance**, **Notices** and **Calendar**; M4 adds **Homework**
(list/filter by section/subject/status, completion counts, overdue flags,
per-student done/pending roster, create/edit/publish/archive), **Marks**
(assessments draft → submitted → approved → published, marks grid with
0–max validation and absent/exempt toggles, submit/approve/return/publish
with confirmations, reason-required corrections to published marks, version
history) and **Report Cards** (student + term picker, subject totals/%/grade,
attendance %, print-friendly layout via a print stylesheet, demo-labelled
grade-band configuration with admin editing). Dashboard cards for homework
completion and marks awaiting approval/publish click through to those pages.
Homework/Marks/Report Cards are hidden for Accounts (backend 403) and
read-only for Principal.

M5 adds **Fees** (Accounts + School Admin full, Principal read-only,
teacher/student/guardian no console access; Accounts lands on Fees):
collections summary cards (collections today, outstanding, overdue
count/amount, paid/partially-paid/unpaid) click through to filtered
invoice/payment lists; fee heads + versioned fee structures (create/edit,
superseded versions shown, 409 on editing an invoiced structure surfaced
with a "new version" path, late-fee config default off and demo-labelled);
invoices with grade/section/term/status/overdue/search filters, idempotent
generation by section/grade/student with created/existing/skipped summary,
invoice detail with snapshot line items, waive/cancel and concessions
add/revoke (all reason-required and confirmed); manual office payment
recording (cash/cheque/UPI-at-office/bank, ₹ input converted to integer
paise, partial allowed, overpay refused, one idempotency key per form
attempt so retries cannot double-record) with a printable receipt (logo in
white tile, DEMO badge, print stylesheet; reversed payments' receipts print
as VOID and stay in the ledger); payments ledger with reversal; per-student
fee ledger timeline with outstanding balance; dashboard fee cards for
admin/principal/accounts. Amounts display as ₹ with Indian (lakh) grouping.
**Online payment is a disabled, labelled adapter** ("Online payment not
enabled — school to choose provider") — no checkout exists. Note: Accounts
cannot read `/admin/grades|terms|sections`, so its grade/term/section
choices are derived from fee structures + the student list (labelled in the
UI); creating the first structure for a brand-new grade/term needs School
Admin. Every screen has loading / empty / error states; there are no dummy
buttons.

Design: 240px navy (`#102A42`) sidebar, 64px toolbar, gold (`#D89A15`,
gradient `#F4BA35→#D89A15`) primary actions, Roboto/system sans, dense
accessible tables. The official logo (`public/assets/school-logo.webp`,
copied unmodified from `preview/assets/`) always sits inside a white rounded
tile and is never recoloured. A **DEMO · synthetic data** badge is always
visible in the top bar.

## Honest gaps / notes

- **Not yet run against the live backend** — it was built in parallel with the
  backend against the written contract. `npm run build` passes and every fetch
  path was grep-checked against the contract, but a first end-to-end pass
  (login → each screen with each demo role) still needs doing once the backend
  is up. Response shapes that the contract leaves loose are handled
  defensively (e.g. guardian-links list under `links` or `items`; `/me` flat
  or wrapped in `user`; publish returning the version directly or nested).
- No automatic token refresh: when the access token expires, the next call
  returns `401` and the user signs in again. (`POST /auth/refresh` exists in
  the contract; wiring silent refresh is a small follow-up.)
- Edit-in-place is not offered where the contract's `PATCH` endpoints exist but
  M2 screens didn't call for it (students, academics resources); create +
  list + the specified actions are covered. Teacher-assignment management
  (`/admin/teacher-assignments`) has no screen yet — assignments count is
  shown on Staff, and timetable periods pick teachers directly.
- Desktop-first layout (fixed 240px sidebar); not optimised for phones — the
  mobile app serves teachers/guardians/students.
- No deployment config; run locally or serve `dist/` behind any static host
  with `VITE_API_URL` baked in at build time.

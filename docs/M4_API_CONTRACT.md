# M4 API Contract (backend step 1: homework, assessments/marks, report cards) — v1

Base: `/v1`. JSON. Bearer access token (M2 auth unchanged). Error envelope everywhere:
`{"error": {"code": str, "message": str, "field_errors": {}, "request_id": str, "retryable": bool}}`
Roles: `student | guardian | teacher | school_admin | principal | accounts`. The JWT
**active role** authorises each request; object scope (assigned section+subject,
actively-linked child, self) is checked server-side on every call. Tampered/out-of-scope
IDs → `404` (existence not leaked), except roles with no access to a whole surface → `403`
(see matrix). Dates are `YYYY-MM-DD`; datetimes ISO-8601 with offset. "Today" is the school
timezone (`SCHOOL_TIMEZONE`, default `Asia/Kolkata`). All seed data is synthetic; push/SMS
remain **disabled labelled adapters** (`delivery_status:"push_disabled"`, M3). No file
storage exists yet: homework attachments are a labelled disabled placeholder, never a fake
upload. List endpoints are unpaginated (demo scale, same as M2/M3).

## Decisions (read first)

- **Principal / approval authority:** PRD §2 gives principal/academic coordinator
  "publication approvals", but M2/M3 established principal as **read-only** everywhere.
  M4 keeps that convention: **school_admin approves, publishes, returns and corrects**
  results; principal reads everything (incl. draft marks and publication versions) and
  every write is `403`. Needs school confirmation (PRD §16 exam publication authority);
  flipping it later is a role-check change, not a data change.
- **Grading scheme is configurable data, seeded demo only:** grade bands and assessment
  types are DB rows managed by admin. Seeded rows carry `is_demo:true` and report cards
  carry `grade_bands_are_demo` + `grade_bands_note` until the school confirms its scheme
  (PRD §16). No weighting/rounding policy is implied: subject and overall percentages are
  plain obtained/max × 100, rounded to 2dp.
- **Absent/exempt ≠ 0:** absent/exempt marks are `null`, shown distinctly, and excluded
  from report-card numerator **and** denominator. A scored `0` is a real mark.
- **No rank:** PRD PAR-04 says no public class ranking and rank policy is unconfirmed, so
  report cards return `rank:null, rank_status:"unavailable_policy_not_confirmed"`.
- **Homework submission:** PRD TCH-05 allows offline/file/text submission types. M4
  implements `offline` (student marks done) and `text` (in-app text, versioned, server
  timestamp). `file` is rejected (`422`) until object storage exists. Guardians read
  status but cannot submit/mark-done for a child (PRD PAR-03).
- **Report-card identity:** PRD's representative `GET /report-cards/{id}` is implemented
  as computed per student+term (`/report-cards/me`, `/report-cards/students/{id}?term_id=`)
  because report cards derive from published snapshots; there is no stored report-card row
  to id. JSON shape is suitable for printable HTML rendering by clients; PDF generation is
  not in this step.

## Authz matrix (summary)

| Surface | student | guardian | teacher | school_admin | principal | accounts |
|---|---|---|---|---|---|---|
| Homework create/publish/patch/archive/delete | 403 | 403 | author + assigned section+subject (else 404) | ✔ any | read-only (writes 403) | 403 |
| Homework read | own section, published only | linked children's sections, published only | assigned section+subject (own drafts; others' published) | ✔ all | ✔ read all | 403 |
| Homework done/pending/text-submit | self only | 403 (no impersonation) | 403 | 403 | 403 | 403 |
| Per-student homework/results/report card | self (peer 404) | actively-linked child (else 404) | student in assigned section (else 404) | ✔ | ✔ read | 403 |
| Assessments list/detail/marks entry | 403 | 403 | assigned section+subject (else 404) | ✔ any | ✔ read all | 403 |
| Submit for review | 403 | 403 | assigned section+subject | ✔ | 403 | 403 |
| Approve / return / publish / correct | 403 | 403 | 403 | ✔ | 403 (read-only decision) | 403 |
| Publication versions | 403 | 403 | assigned section+subject | ✔ | ✔ read | 403 |
| Published results / report card | self, published only | linked child, published only | assigned-section student | ✔ | ✔ read | 403 |
| Assessment types list | ✔ read | ✔ read | ✔ read | ✔ | ✔ read | 403 |
| Assessment types / grade bands admin | 403 | 403 | 403 | ✔ write | ✔ read | 403 |
| `GET /dashboard` additions | homework counts + latest result | per-child same | homework summary + assessment counts | homework/assessment counts + awaiting queues | same, `read_only:true` | unchanged minimal (no academic keys) |

## Homework

Lifecycle: `draft → published → archived` (archive, never hard-delete once published;
draft delete `204`). Per-student status `pending | done` (no row = pending).
`is_overdue` (pending and `due_date` before school-today) and `is_late` (done after
`due_date`) are computed server-side.

```json
{"id","section_id","section","grade","subject_id","subject",
 "teacher_user_id","teacher","title","description","due_date","is_overdue",
 "submission_type":"offline"|"text","status":"draft"|"published"|"archived",
 "attachments":[],"attachments_status":"disabled_no_storage",
 "published_at","created_at","updated_at",
 // staff only:
 "completion":{"total","done","pending","overdue"},
 "students":[{"student_id","display_name","admission_no","status",
   "is_overdue","is_late","submission_text","submission_version",
   "submitted_at","done_at"}],            // detail only
 // student context (self or ?student_id=):
 "student_id","student_status":{"status","is_overdue","is_late",
   "submission_text","submission_version","submitted_at","done_at"},
 // guardian without student_id:
 "child_statuses":[{"student_id","display_name", ...same status fields}]}
```

- `POST /homework` `{section_id, subject_id, title, description?, due_date,
  submission_type?, publish?}` → `201`. Teacher assigned section+subject or admin;
  `publish:true` publishes immediately (same rules/notifications as publish endpoint).
- `GET /homework?section_id=&subject_id=&status=&student_id=` → `{"homework":[…]}` by due
  date. `status` = `draft|published|archived` (lifecycle) or `pending|done|overdue`
  (per-student; guardian matches any linked child). Student caller is scoped to own
  section published; `student_id` applies per-student scope (peer/other child `404`).
- `GET /homework/me?status=pending|done|overdue` — student only.
- `GET /homework/students/{student_id}?status=…` — per matrix; includes archived.
- `GET /homework/{id}?student_id=` — detail (staff get roster + completion).
- `PATCH /homework/{id}` `{title?, description?, due_date?, submission_type?}` — author
  teacher (still assigned) or admin; archived → `409`. Audited (`homework.update`,
  before/after — due-date changes keep history, PRD TCH-05).
- `DELETE /homework/{id}` — draft only (`204`); published/archived → `409`.
- `POST /homework/{id}/publish` — draft → published, **idempotent** re-publish (`200`, no
  duplicate notifications). Notifies enrolled students + actively-linked guardians in-app
  (category `homework`, generic body, dedupe key). Archived → `409`. Audited.
- `POST /homework/{id}/archive` — idempotent; archived homework leaves student lists.
- `POST /homework/{id}/done` / `POST /homework/{id}/pending` — student self, published
  own-section only (else `404`); guardian/staff `403`.
- `POST /homework/{id}/submit` `{text}` — student self, `submission_type:"text"` only
  (offline → `422`); sets done, increments `submission_version`, server `submitted_at`.
  Teacher reads text in the detail roster. Feedback/grading of submissions (TCH-06
  release flow) is **not** in this step — labelled gap.

## Assessment types & grade bands (configuration)

```json
// assessment type
{"id","name","code","description","is_demo","status":"active"|"inactive"}
// grade band (inclusive percentage bounds)
{"id","grade_label","min_percentage","max_percentage","sort_order",
 "is_demo","status":"active"|"inactive"}
```

- `GET /assessment-types` — active types (all roles except accounts).
- `GET /admin/assessment-types`, `POST /admin/assessment-types` `{name, code,
  description?}` (`201`; duplicate code `409`; admin-created rows `is_demo:false`),
  `PATCH /admin/assessment-types/{id}` `{name?, description?, status?}` — admin write,
  principal read. Inactive types cannot be used for new assessments (`422`).
- `GET /admin/grade-bands` → `{"grade_bands":[…by sort_order], "grade_bands_are_demo":bool}`
  — admin/principal.
- `POST /admin/grade-bands` `{grade_label, min_percentage, max_percentage, sort_order?,
  is_demo?}` (`201`), `PATCH /admin/grade-bands/{id}` — admin only. Validation: bounds
  0–100, `min ≤ max`, no overlap with another **active** band, unique label (`422`/`409`).
  Retire a band with `status:"inactive"` before replacing its range.

Seeded demo bands: A+ 90–100, A 80–89.99, B 70–79.99, C 60–69.99, D 50–59.99,
E 33–49.99, F 0–32.99 (all `is_demo:true`). Seeded demo types: `UNIT_TEST`,
`TERM_EXAM`, `CLASS_TEST` (all `is_demo:true`).

## Assessments & marks

Workflow: `draft → submitted → approved → published`, each transition a separate explicit
action (PRD TCH-07: "release is a separate explicit action"). `submitted|approved` may be
returned to `draft` by admin with remarks. Publication writes an **immutable snapshot**
(version 1); corrections create version 2, 3, … Students/guardians only ever read the
latest snapshot.

```json
{"id","section_id","section","grade","subject_id","subject","term_id",
 "term":{"id","name","academic_year","starts_on","ends_on"},
 "assessment_type_id","assessment_type","assessment_type_code","title",
 "max_marks","assessment_date","status","created_by_user_id","created_by",
 "submitted_by_user_id","submitted_at","approved_by_user_id","approved_at",
 "published_by_user_id","published_at","return_remarks",
 "publication_version",            // 0 = never published
 "created_at","updated_at",
 // detail only:
 "marks":[{"student_id","display_name","admission_no","entered",
   "state":"present"|"absent"|"exempt"|null,"absent","exempt",
   "marks_obtained","max_marks","percentage"}],
 "entry_summary":{"total_students","entered","missing","absent","exempt"}}
```

- `POST /assessments` `{section_id, subject_id, assessment_type_id, title, max_marks,
  term_id?, assessment_date?}` → `201` draft. Teacher assigned section+subject or admin.
  `term_id` omitted → latest term of the current academic year (`422` if none configured);
  unknown/cross-school ids `404`.
- `GET /assessments?section_id=&subject_id=&term_id=&status=` — staff only; teacher scoped
  to assigned pairs; admin/principal all.
- `GET /assessments/{id}` — detail with roster marks + entry summary (staff only).
- `PATCH /assessments/{id}` `{title?, max_marks?, term_id?, assessment_type_id?,
  assessment_date?}` — draft only (`409` otherwise); lowering `max_marks` below entered
  marks → `422`.
- `PUT /assessments/{id}/marks` `{marks:[{student_id, marks_obtained?, absent?,
  exempt?}]}` — draft only (`409` otherwise), bulk upsert (partial allowed). Validation
  (`422`): student enrolled in section, no duplicates, `0 ≤ marks_obtained ≤ max_marks`,
  marks required unless absent/exempt, absent/exempt must carry **no** marks, not both
  absent and exempt. Audited (`assessment.marks_draft`, entry count).
- `POST /assessments/{id}/submit-review` — teacher/admin. Requires an entry (scored,
  absent or exempt) for **every** enrolled student, else `422` with
  `error.field_errors.missing_student_ids` (ADM-05: no publication with missing marks
  unless documented exemption). Idempotent when already submitted. Audited.
- `POST /assessments/{id}/approve` — **admin only**; `submitted → approved`, idempotent
  when approved, else `409`. Audited.
- `POST /assessments/{id}/return` `{remarks}` (required) — **admin only**;
  `submitted|approved → draft`, remarks stored on the assessment and audited; teacher
  edits and resubmits (remarks clear on submit).
- `POST /assessments/{id}/publish` — **admin only**; `approved → published` only
  (publish-before-approve `409`). Writes snapshot v1, notifies section students +
  actively-linked guardians in-app (category `result`, generic body with **no marks**,
  dedupe key). Idempotent re-publish (`200`, same version, no duplicate snapshot or
  notifications). Audited.
- `POST /assessments/{id}/corrections` `{reason, marks:[…same mark shape…]}` — **admin
  only**, published only (`409` before publication). Reason required (`422` without).
  Applies validated changes, writes a **new snapshot version**, notifies families
  (generic "result corrected"), audited (`assessment.correction`) with reason +
  before/after per student. Response is the detail plus
  `"correction":{"version","reason"}`.
- `GET /assessments/{id}/versions` — staff in scope (principal read):
  `{"assessment_id","current_version","versions":[{"version","is_correction",
  "correction_reason","published_by_user_id","published_by","published_at",
  "marks":[{"student_id","state","absent","exempt","marks_obtained","max_marks",
  "percentage"}]}]}`. Prior snapshots are never mutated.

## Published results & report card

- `GET /results/me?term_id=` (student), `GET /results/students/{student_id}?term_id=`
  (per matrix) → `{"student_id","display_name","admission_no","section_id","section",
  "grade","term_id","results":[…]}` — **published snapshots only**; draft/submitted/
  approved assessments are absent entirely (not labelled with scores). Result item:
  ```json
  {"assessment_id","title","subject_id","subject","assessment_type",
   "assessment_type_code","term_id","assessment_date","state","absent",
   "exempt","marks_obtained","max_marks","percentage","grade",
   "publication_version","published_at"}
  ```
  `percentage`/`grade` are `null` for absent/exempt. Unknown `term_id` → `404`.
- `GET /report-cards/me?term_id=`, `GET /report-cards/students/{student_id}?term_id=` —
  per-student per-term aggregate from published snapshots only. `term_id` omitted → latest
  term with published results for the student, else latest term of the current year.
  ```json
  {"student_id","display_name","admission_no","section_id","section","grade",
   "term":{"id","name","academic_year","starts_on","ends_on"},
   "subjects":[{"subject_id","subject","assessments":[result items],
     "marks_obtained","max_marks","percentage","grade",
     "absent_count","exempt_count"}],
   "total_marks_obtained","total_max_marks","overall_percentage",
   "overall_grade","grade_bands_are_demo","grade_bands_note",
   "attendance":{M3 summary},"attendance_percentage",
   "rank":null,"rank_status":"unavailable_policy_not_confirmed",
   "published_assessments","generated_at"}
  ```
  Subject totals sum that subject's scored published assessments in the term;
  absent/exempt assessments are listed in `assessments` with counts and excluded from
  totals. A subject with only absent/exempt entries has `marks_obtained/max_marks/
  percentage/grade = null`. Overall values are explicit `null` when the student has no
  scored published assessment in the term — never fabricated 0. Attendance uses the M3
  summary over the term's date range (submitted/locked days only; `null` percentage when
  no such days). Shape is suitable for printable HTML rendering; PDF is a later step.

## Dashboard additions (`GET /dashboard`, backward compatible)

All M3 keys unchanged. Additions, computed from the DB:

- **student**: `student.homework {pending, overdue, done, total}` and
  `student.latest_result {term_id, term, overall_percentage, overall_grade,
  grade_bands_are_demo, published_assessments} | null`, mirrored as top-level `homework`,
  `homework_pending`, `latest_result`.
- **guardian**: same `homework` + `latest_result` inside each `children[]` block
  (per linked child, no sibling mixing).
- **teacher**: `homework_summary {published, drafts, archived, expected_submissions,
  done_submissions, pending_submissions, overdue_items}` over assigned pairs, and
  `assessments {draft, submitted, approved, published}`.
- **school_admin / principal**: `homework {draft, published, archived}`,
  `assessments {draft, submitted, approved, published}`,
  `assessments_awaiting_approval` (submitted), `assessments_awaiting_publication`
  (approved).
- **accounts**: unchanged minimal shape — no homework/assessment/result keys.

## Notifications (additions)

New categories `homework` and `result` (in-app inbox; `delivery_status:"push_disabled"`).
Created on homework publish and result publish/correction for enrolled students +
actively-linked guardians of the section, excluding the actor; dedupe keys make
re-publish idempotent. Bodies are generic (PRD COMMON-02: no marks/identity in previews).

## Seed additions (synthetic, idempotent)

Re-running `python -m app.seed` creates no duplicates and never overwrites existing rows;
no notifications are backfilled. M4 adds: a `Term 2` (2026-10-01–2027-03-31, so the
report-card attendance window covers seeded M3 attendance), 3 demo assessment types,
7 demo grade bands, 6 homework items (VIII-A Maths: pending, overdue, text-submission
done by `student@`, one draft; V-B Maths: pending, overdue-with-dones), 7 assessments in
Term 2 (5 published with v1 snapshots — VIII-A Maths/Science/English incl. one absent,
V-B Maths/English; 1 draft with partial marks; 1 submitted awaiting approval).
Demo check: `student@demo.msd` report card = 103/125 = 82.4% grade A (demo bands);
guardian's V-B child = 58/75 = 77.33% grade B. Due dates are relative to seed day, so
pending/overdue states hold on a fresh seed; re-seeding an old DB does not move them.
Demo accounts unchanged (`*@demo.msd` / `Demo@12345`).

## Migration

Alembic `0003` adds the eight M4 tables (`homework`, `homework_student_statuses`,
`assessment_types`, `grade_bands`, `assessments`, `mark_entries`,
`result_publications`, `published_marks`); `create_all` still works for SQLite dev/tests.
No new environment variables. API version `0.4.0-m4`.

## Honest gaps (M4 step 1)

- No file/photo homework attachments or submissions (no object storage) — labelled
  `attachments_status:"disabled_no_storage"`; text submission only.
- No teacher feedback/return-for-revision/release flow on homework submissions (TCH-06),
  no rubric, no scheduled homework publish, no homework reminders.
- No report-card PDF, remarks, weightings, or rank; grade bands/types are demo-labelled
  until the school confirms policy; principal-vs-admin approval authority needs school
  confirmation (decision above).
- No correction *requests* from students/guardians (admin corrects directly, audited);
  no subject-trend analytics (PAR-04 trends are client-side over `/results` for now).
- Push/SMS/email remain disabled adapters; Postgres path unchanged from M2/M3
  (implemented, not yet run against real Postgres); migration `0003` verified on SQLite.

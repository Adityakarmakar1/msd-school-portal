# M3 API Contract (backend step 1: attendance, notifications, notices, calendar, dashboards) — v1

Base: `/v1`. JSON. Bearer access token (M2 auth unchanged). Error envelope everywhere:
`{"error": {"code": str, "message": str, "field_errors": {}, "request_id": str, "retryable": bool}}`
Roles: `student | guardian | teacher | school_admin | principal | accounts`. The JWT
**active role** authorises each request; object scope is checked server-side on every call.
Tampered/out-of-scope IDs → `404` (existence not leaked), except roles with no access to a
whole surface → `403` (see matrix). Dates are `YYYY-MM-DD`; datetimes ISO-8601 with offset.
"Today" is the school timezone (`SCHOOL_TIMEZONE`, default `Asia/Kolkata` per PRD), not UTC.
All data is synthetic in the seed; push/SMS are **disabled labelled adapters** (see Notifications).

## Authz matrix (summary)

| Surface | student | guardian | teacher | school_admin | principal | accounts |
|---|---|---|---|---|---|---|
| Attendance register (create/mark/submit) | 403 | 403 | assigned section only (else 404) | ✔ any section | read-only (writes 403) | 403 |
| Attendance lock/unlock/correction | 403 | 403 | 403 | ✔ | 403 | 403 |
| Student attendance read | self only (peer 404) | actively-linked child only (else 404) | student in assigned section (else 404) | ✔ | ✔ read | 403 |
| Pending / section summary | 403 | 403 | assigned sections | ✔ all | ✔ read all | 403 |
| Admin attendance overview | 403 | 403 | 403 | ✔ | ✔ read | 403 |
| Notifications (own inbox) | ✔ own | ✔ own | ✔ own | ✔ own | ✔ own | ✔ own |
| Notice authoring | 403 | 403 | **own assigned sections only** (other audience 403, unassigned section 404) | ✔ any audience | 403 | 403 |
| Notice inbox | own grade/section + whole-school + `student` role | linked children's grade/section + whole-school + `guardian` role | assigned sections/grades + whole-school + `teacher`/`staff` role | all (oversight) | all (read-only) | whole-school + `accounts`/`staff` role |
| Calendar write | 403 | 403 | 403 | ✔ | 403 | 403 |
| Calendar list | audience-scoped, published only | audience-scoped | audience-scoped | all incl. drafts | all incl. drafts, read-only | whole-school + own/staff role |
| `GET /dashboard` | student shape | guardian shape | teacher shape | admin shape | admin shape, `read_only:true` | minimal shape |

Audience model (notices + calendar): `audience_type` = `whole_school | grade | section | role`;
`audience_ref` = grade id / section id / role name (`student|guardian|teacher|school_admin|principal|accounts|staff`,
where `staff` = teacher+school_admin+principal+accounts), `null` for `whole_school` (any supplied
ref is normalised to `null`). Missing ref for grade/section/role → `422`; unknown grade/section id
→ `404`; unknown role → `422`. Role audiences match the caller's **active role**.

## Attendance

Session lifecycle: `draft → submitted → locked`. One session per section+date (unique).
Record status: `present | absent | late | leave` (+ optional `note`).

Session shape (roster included except in list responses):
```json
{"id","section_id","section","grade","date","status",
 "counts":{"present","absent","late","leave","marked","unmarked","total"},
 "roster":[{"student_id","display_name","admission_no","status":null|"present"|…,"note"}],
 "created_by_user_id","submitted_by_user_id","submitted_at",
 "locked_by_user_id","locked_at","created_at","updated_at"}
```

- `POST /attendance/sessions` `{section_id, date}` — get-or-create register.
  `201` created / `200` already existed (same id; never duplicates). Teacher assigned or admin.
- `GET /attendance/sessions?section_id=&date=` → `{"sessions":[session without roster]}`.
  Teacher sees assigned sections only; admin/principal all.
- `GET /attendance/sessions/{id}` → session with roster + current marks.
- `POST /attendance/sessions/{id}/marks` `{marks:[{student_id,status,note?}], mark_all_present?:bool}`
  — bulk upsert in draft. With `mark_all_present:true` everyone is first set present, then
  `marks` apply as exceptions. `422` if a student is not enrolled in the section or duplicated
  in the payload. `409` if not draft.
- `POST /attendance/sessions/{id}/save-draft` — same payload/semantics as `/marks` (explicit
  draft save; status stays `draft`).
- `POST /attendance/sessions/{id}/mark-all-present` `{marks:[exceptions]}` — forces
  `mark_all_present:true`, then applies exceptions.
- `POST /attendance/sessions/{id}/submit` — validates **every** enrolled student is marked,
  else `422` with `error.field_errors.unmarked_student_ids:[…]` (session stays draft, no
  notifications). On success: status `submitted`, absence notifications created (below), audited
  (`attendance.submit`). **Idempotent**: re-submit of submitted/locked returns `200` same state,
  no duplicate notifications.
- `POST /attendance/sessions/{id}/lock` — admin only. `submitted → locked`; already locked →
  `200` idempotent; draft → `409`. Audited (`attendance.lock`).
  **Lock-window policy is undecided (PRD §16): default is manual admin lock.**
  `ATTENDANCE_LOCK_AFTER_HOURS=0` (default) disables auto-lock; if set `>0`, a submitted session
  lazily transitions to `locked` (locked_by `null`) once that many hours pass since submission,
  checked on access (no scheduler).
- `POST /attendance/sessions/{id}/unlock` `{reason}` (required, else `422`) — admin only.
  `locked → submitted`, `submitted → draft` (reopens teacher editing); draft → `409`. Audited
  (`attendance.unlock`, reason + from/to status). Resubmit after unlock does not duplicate
  absence notifications (dedupe keys).
- `POST /attendance/sessions/{id}/corrections` `{reason, marks:[{student_id,status,note?}]}` —
  admin only, **after submit/lock** (draft → `409`, use `/marks`). Status unchanged. Audited
  (`attendance.correction`) with `reason`, `before`/`after` status per student. A correction that
  newly marks a student absent sends the absence notification; removing an absence does **not**
  retract an already-delivered in-app alert.
- `GET /attendance/pending?date=` (default today) →
  `{"date","pending":[{"section_id","section","grade","date","session_id":null|id,"status":"not_started"|"draft","counts"}]}`.
  Teacher: assigned sections. Admin/principal: all sections.
- `GET /attendance/sections/{section_id}/summary?date=` → one section-day object (same shape as
  a pending entry; `status` may also be `submitted`/`locked`).
- `GET /admin/attendance/overview?date=` (admin/principal) →
  `{"date","sections":[section-day…],"totals":{"sections","submitted","locked","draft","not_started","submitted_or_locked","pending"}}`
  where `pending = draft + not_started`.
- `GET /attendance/me?from=&to=` — student only; own record (below).
- `GET /attendance/students/{student_id}?from=&to=` — per matrix above. Only
  **submitted/locked** sessions are listed/counted (draft marks never shown to student/guardian):
```json
{"student_id","display_name","admission_no","section_id","section","grade",
 "records":[{"date","session_id","session_status","section_id","section","grade","status","note"}],
 "summary":{"present","absent","late","leave","total","denominator","percentage"}}
```
  `percentage = (present + late) / total × 100` (2dp; leave counts in the denominator).
  `percentage` is explicit **`null`** when `total` is 0 (no submitted days) — never 0/100.
  `from`/`to` filter both records and summary.

## Notifications (in-app inbox; push disabled)

Created on: attendance submit/correction (absence), notice publish, calendar publish
(create-as-published or draft→published; later edits do not re-notify). Recipients are the
**primary audience** (enrolled students, actively-linked guardians, assigned teachers;
whole-school/role via role grants), excluding the author; disabled accounts skipped,
pending-activation accounts still receive the inbox record. Admin/principal are not notified
about every section item (they have oversight lists).

**Absence recipients (decision):** every actively-linked guardian **and** the student's own
account. Inactive links receive nothing.

```json
{"id","category":"attendance_absence"|"notice"|"calendar"|"system","title","body",
 "related_type":"attendance_session"|"notice"|"calendar_event","related_id","student_id":null|id,
 "is_read","read_at","delivery_status":"push_disabled","created_at"}
```
`delivery_status` is always `"push_disabled"` in M3: **no push/SMS is sent or claimed** until the
school approves a provider. The in-app inbox is the record (PRD COMMON-02).

- `GET /notifications?unread=true&category=&limit=50` → `{"notifications":[…newest first],"unread_count"}` (own only).
- `GET /notifications/unread-count` → `{"unread_count"}`.
- `POST /notifications/{id}/read` → notification. Another user's id → `404`.
- `POST /notifications/read-all?category=` → `{"marked_read","unread_count"}`.

## Notices

```json
{"id","title","body","category","audience_type","audience_ref","audience_label",
 "status":"draft"|"published","pinned","requires_ack","author_user_id","author",
 "publish_at","published_at","expires_at","is_expired","is_scheduled",
 "is_read","read_at","acknowledged_at","created_at","updated_at"}
```
`category` is a free string (default `"general"`; seed uses `general|exam|academic`).
`is_read`/`acknowledged_at` are per-caller.

- `POST /notices` `{title, body?, category?, audience_type?, audience_ref?, pinned?, requires_ack?, publish_at?, expires_at?, publish?:bool}`
  → `201` draft, or published immediately if `publish:true`. Admin: any audience.
  **Teacher: `audience_type:"section"` for an assigned section only** (decision: PRD ADM-07
  "authorized staff" read as allowing section notices by the section's teachers, enforced
  strictly). `expires_at ≤ publish_at` → `422`.
- `GET /notices?unread=true&category=` → `{"notices":[…],"unread_count"}` — caller's inbox:
  published, `publish_at` reached, not expired, audience-visible; pinned first, then newest.
  Expired/scheduled notices are excluded here.
- `GET /notices/authored` — admin/teacher: own notices incl. drafts.
- `GET /admin/notices?status=` — admin/principal: **all** notices incl. drafts/scheduled/expired.
- `GET /notices/{id}` — audience-visible published (expired returns flagged `is_expired:true`),
  or author/admin/principal. Draft/scheduled for audience → `404`.
- `PATCH /notices/{id}` — draft only (published → `409`); admin any, teacher own draft
  (audience re-validated against teacher scope).
- `DELETE /notices/{id}` — draft only (`204`); published → `409`.
- `POST /notices/{id}/publish` — draft → published, idempotent re-publish (`200`, no duplicate
  notifications). Sets `published_at`; `publish_at` defaults to now. A **future `publish_at`**
  means scheduled: invisible to the audience until then, and **no notification is generated at
  the scheduled time** (no scheduler yet — labelled gap; publish manually at/after the time by
  editing `publish_at` while still draft, or accept inbox-only visibility).
- `POST /notices/{id}/read` / `POST /notices/{id}/ack` → notice with caller's read state.
  Ack also marks read; meaningful when `requires_ack:true`, allowed regardless, and is never
  treated as consent (PRD COMMON-02). Non-live/invisible notice → `404`.

## Calendar

```json
{"id","title","description","category","starts_at","ends_at","all_day","location",
 "audience_type","audience_ref","audience_label","status":"draft"|"published",
 "author_user_id","author","created_at","updated_at"}
```
- `GET /calendar/events?from=&to=` → `{"events":[…by starts_at],"from","to"}` — events
  **overlapping** `[from,to]`, audience-scoped; drafts only for admin/principal.
  Defaults: `from` = start of today (school tz), `to` = `from + 30 days`. `to < from` → `422`.
- `GET /admin/calendar/events?from=&to=` — admin/principal, same shape incl. drafts.
- `POST /calendar/events` — admin only, `201`. `{title, starts_at, ends_at, description?,
  category?, all_day?, location?, audience_type?, audience_ref?, status?}` (default
  `published`). `ends_at` must be after `starts_at` (equal allowed only for `all_day`) else `422`.
  All-day convention: `starts_at`/`ends_at` are the day bounds the client sends (e.g. local
  midnight to next midnight); the API stores/returns them as given (normalised to ISO offsets).
- `GET /calendar/events/{id}` — audience-visible published, or admin/principal; else `404`.
- `PATCH /calendar/events/{id}` / `DELETE /calendar/events/{id}` (`204`) — admin only.
  Draft → published via PATCH notifies the audience once; other edits do not re-notify.

## Role dashboards

`GET /dashboard` (any authenticated role; shape by active role). Common keys:
`{"role","date","unread_notifications","unread_notices","latest_notices":[≤3, pinned first],
"upcoming_events":[≤3 published, audience-scoped, soonest first]}`.
All aggregates are computed from the DB; missing data is explicit `null`/empty.

- **student**: + `student:{student_id,display_name,admission_no,section_id,section,grade,
  attendance:{…summary…},today_timetable:[periods]}` and mirrors `attendance`, `today_timetable`.
  Period: `{id,section_id,section,grade,subject_id,subject,teacher,teacher_user_id,
  day_of_week(1=Mon..6=Sat),period_no,start_time,end_time,room}` from the **published** timetable
  for today (school tz); `[]` on Sunday/no published timetable.
- **guardian**: + `children:[student block + relationship, can_pay, can_pickup]` for
  actively-linked children only.
- **teacher**: + `assigned_sections:[{section_id,section,grade,subjects[],is_class_teacher,
  student_count,attendance_today:section-day}]`, `pending_attendance:[section-day…]` (today,
  assigned only), `today_timetable:[periods where teacher]`.
- **school_admin / principal**: M2 admin counts (`students, guardians, staff, sections,
  subjects, pending_invites, timetable:{status,version}`) +
  `attendance_today:{date,sections,submitted,locked,draft,not_started,submitted_or_locked,pending}`,
  `attendance_sections:[section-day…]`, `notices:{published,drafts}`, `upcoming_events_count`,
  `read_only` (`true` for principal). M2 `GET /admin/dashboard` is unchanged.
- **accounts**: minimal — common keys + `read_only:true, students, sections`. No attendance keys.

## Seed additions (synthetic, idempotent)

Re-running `python -m app.seed` creates no duplicates and never overwrites existing rows.
M3 adds: submitted attendance for the past **10 school days** (Mon–Fri) for all 3 seeded
sections (deterministic mostly-present pattern, ~92% present+late), **today's VIII-A register
left as an unsubmitted draft** (pending list non-empty any weekday; VIII-B/V-B have no register
today = `not_started`), 4 published notices (whole-school pinned, grade VIII with
`requires_ack`, VIII-A section by teacher, guardian role) + 1 draft, 4 upcoming calendar events
(whole-school, grade VIII, VIII-A section, staff role). Seeded history/notices/events are
inserted directly — **no notifications are backfilled** for them; in-app alerts start from live
submissions/publishes. Demo accounts unchanged (`*@demo.msd` / `Demo@12345`).

## Config (new)

| Variable | Default | Meaning |
|---|---|---|
| `SCHOOL_TIMEZONE` | `Asia/Kolkata` | "Today" for pending/dashboards/calendar defaults |
| `ATTENDANCE_LOCK_AFTER_HOURS` | `0` | `0` = manual admin lock only (policy undecided); `>0` = lazy auto-lock N hours after submit |

## Honest gaps (M3 step 1)

- Push/SMS/email: disabled adapters only (`delivery_status:"push_disabled"`); no provider,
  no device tokens, no delivery/read receipts beyond in-app read state.
- Scheduled notices (`publish_at` future) become visible in inboxes at the time but generate
  no notification then (no scheduler/background worker).
- No leave-application workflow, correction *requests* (admin corrects directly), substitute
  teacher grants, offline draft sync, or attendance export yet (PRD ADM-04/TCH-04 remainder).
- Notice attachments, recipient-count preview, emergency-alert flow: not in this step.
- Postgres path unchanged from M2 (implemented, not yet run against real Postgres);
  migration `0002` adds the six M3 tables (verified on SQLite).

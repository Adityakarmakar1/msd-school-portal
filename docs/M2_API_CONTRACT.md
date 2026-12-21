# M2 API Contract (backend ⇄ admin-web) — v1

Base: `/v1`. JSON. Bearer JWT access token. Error envelope everywhere:
`{"error": {"code": str, "message": str, "field_errors": {}, "request_id": str, "retryable": bool}}`
Tampered/out-of-scope IDs → 403 or 404 without leaking existence. Roles:
`student | guardian | teacher | school_admin | principal | accounts`.
Active role is a JWT claim; switch-role returns a fresh access token.

## Auth
- `POST /auth/login` `{identifier, password}` → `{access_token, refresh_token, token_type:"bearer", expires_in, user:{id, display_name, identifier, roles[], active_role}}`. Generic 401 on any failure; rate-limited (429).
- `POST /auth/refresh` `{refresh_token}` → same shape, rotated (old refresh revoked).
- `POST /auth/logout` `{refresh_token}` → 204, refresh revoked.
- `POST /auth/activate` `{token, password}` → `{user}`; token single-use + expiry; reuse → 400/401.
- `POST /auth/switch-role` `{role}` (Bearer) → `{access_token, active_role, roles[]}`; role must be granted.
- `GET /me` → user + profile summary. `GET /me/roles` → `{roles[], active_role}`.
- `GET /me/children` (guardian) → `{children:[{student_id, display_name, admission_no, section, grade, relationship, can_pay, can_pickup}]}` active links only.
- `GET /me/assignments` (teacher) → `{assignments:[{section_id, section, grade, subject, is_class_teacher}]}`.
- `GET /children/{student_id}` → student detail; guardian: active link only; student: self only; teacher: assigned section only; school_admin/principal: any in school; accounts: denied.
- `GET /teacher/classes` → assigned sections with student counts.
- `GET /classes/{section_id}/roster` → students; teacher assigned to section or admin/principal only.
- `GET /health` (no /v1 prefix needed, also fine at root) → `{status:"ok", service, version}`.

## Admin (school_admin = full; principal = read-only + audit; accounts = read students/dashboard only, NO edits)
- `GET /admin/dashboard` → `{students, guardians, staff, sections, subjects, pending_invites, timetable:{status, version}}` counts from DB.
- `GET /admin/students?search=&section_id=` → `{students:[{id, user_id, display_name, identifier, admission_no, section, grade, status, account_status}]}`; `POST /admin/students` create (see people); `GET/PATCH /admin/students/{id}`.
- `GET /admin/guardians?search=` → `{guardians:[{id, user_id, display_name, identifier, email, phone, children_count, account_status}]}`.
- `GET /admin/staff?search=` → `{staff:[{user_id, display_name, identifier, roles[], assignments_count, account_status}]}`.
- `POST /admin/people` `{kind:"student"|"guardian"|"staff", display_name, identifier, email?, phone?, admission_no?, section_id?, roles?[]}` → 201 `{person:{...}, activation_token, activation_expires_at}`. Account starts `pending_activation`. Duplicate identifier/admission → 409.
- `POST /admin/users/{user_id}/invite` → `{activation_token, activation_expires_at}` (invalidates prior).
- `POST /admin/users/{user_id}/revoke-sessions` → 204. `POST /admin/users/{user_id}/disable` / `/enable` → user.
- `GET /admin/guardian-links?student_id=&guardian_id=`; `POST /admin/guardian-links` `{guardian_id, student_id, relationship, can_pay, can_pickup}` (ids are Guardian/Student profile ids); `PATCH /admin/guardian-links/{id}` `{status:"active"|"inactive", can_pay, can_pickup, relationship}`.
- `POST /admin/imports/students/dry-run` `{csv_text}` → `{summary:{total, ok, duplicates, errors}, rows:[{row_number, status:"ok"|"duplicate"|"error", errors:[], data:{}}]}`. CSV header: `admission_no,display_name,identifier,grade_name,section_name,guardian_identifier,relationship` (last two optional; guardian must already exist if given). No writes.
- `POST /admin/imports/students/commit` `{csv_text}` → same shape + `{created, skipped}`; creates only ok rows, never overwrites; re-committing the same CSV creates 0 new (idempotent).
- Academics CRUD: `GET/POST /admin/academic-years` `{name, starts_on, ends_on, is_current}`, `/admin/terms` `{academic_year_id, name, starts_on, ends_on}`, `/admin/grades` `{name, sort_order}`, `/admin/sections` `{grade_id, name, capacity}`, `/admin/subjects` `{name, code}`; `PATCH /admin/{resource}/{id}` for each. Lists return `{items:[...]}`.
- `GET/POST /admin/teacher-assignments` `{teacher_user_id, section_id, subject_id, is_class_teacher}`; `DELETE /admin/teacher-assignments/{id}`.
- `GET /admin/timetable?section_id=` → `{version:{id, number, status}, periods:[{id, section_id, section, grade, subject, teacher, teacher_user_id, day_of_week, period_no, start_time, end_time, room}]}`.
- `POST /admin/timetable/periods` `{section_id, subject_id, teacher_user_id, day_of_week(1-6), period_no, start_time:"HH:MM", end_time, room}` → 201 or 409 on section/teacher/room slot conflict (same draft version).
- `DELETE /admin/timetable/periods/{id}`; `POST /admin/timetable/publish` → published version (new draft starts for further edits).
- `GET /admin/audit?limit=50` → `{events:[{id, actor, action, target_type, target_id, created_at, metadata}]}` school_admin + principal only.

Seed demo accounts (synthetic, password `Demo@12345` for all, documented in README):
`admin@demo.msd` school_admin · `principal@demo.msd` principal · `accounts@demo.msd` accounts ·
`teacher@demo.msd` teacher (assigned VIII-A Maths + class teacher) · `teacher2@demo.msd` teacher (V-B) ·
`guardian@demo.msd` guardian of 2 children · `guardian2@demo.msd` guardian of 1 other child ·
`student@demo.msd` student. Plus grades V/VIII, sections V-B/VIII-A/VIII-B, subjects, enrollments, published timetable.

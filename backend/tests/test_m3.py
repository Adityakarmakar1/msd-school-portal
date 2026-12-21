"""M3 backend: attendance lifecycle/authz, absence notifications,
notices audience matrix, calendar scoping, role dashboards, seed."""
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.models import (AttendanceSession, CalendarEvent, Notice,
                        Notification)
from app.modules.scope import school_today
from app.seed import seed_demo
from tests.conftest import headers, section_id


def _future(days=30):
    return (school_today() + timedelta(days=days)).isoformat()


def _roster(client, admin, grade="VIII", name="A"):
    sid = section_id(client, admin, grade, name)
    students = client.get(f"/v1/classes/{sid}/roster",
                          headers=admin).json()["students"]
    return sid, students


def _session(client, hdrs, sid, day=None):
    response = client.post("/v1/attendance/sessions", headers=hdrs,
                           json={"section_id": sid, "date": day or _future()})
    assert response.status_code in (200, 201), response.text
    return response


def _notifications(client, hdrs, category=""):
    params = {"category": category} if category else {}
    return client.get("/v1/notifications", headers=hdrs,
                      params=params).json()["notifications"]


def _submit_with_absent(client, teacher, admin, absent_admission="MSD1001"):
    sid, students = _roster(client, admin)
    session = _session(client, teacher, sid).json()
    absent = next(s for s in students
                  if s["admission_no"] == absent_admission)
    marked = client.post(
        f"/v1/attendance/sessions/{session['id']}/mark-all-present",
        headers=teacher,
        json={"marks": [{"student_id": absent["student_id"],
                         "status": "absent"}]})
    assert marked.status_code == 200, marked.text
    submitted = client.post(
        f"/v1/attendance/sessions/{session['id']}/submit", headers=teacher)
    assert submitted.status_code == 200, submitted.text
    return sid, students, absent, submitted.json()


# ------------------------------------------------------------- attendance
def test_attendance_lifecycle_draft_bulk_submit_lock(client, admin, teacher):
    sid, students = _roster(client, admin)
    created = _session(client, teacher, sid)
    assert created.status_code == 201
    session = created.json()
    assert session["status"] == "draft"
    assert session["counts"] == {"present": 0, "absent": 0, "late": 0,
                                 "leave": 0, "marked": 0, "unmarked": 4,
                                 "total": 4}
    assert all(r["status"] is None for r in session["roster"])
    # Get-or-create is idempotent: same register, 200.
    again = _session(client, teacher, sid)
    assert again.status_code == 200 and again.json()["id"] == session["id"]

    late, leave = students[1], students[2]
    marked = client.post(
        f"/v1/attendance/sessions/{session['id']}/marks", headers=teacher,
        json={"mark_all_present": True, "marks": [
            {"student_id": late["student_id"], "status": "late"},
            {"student_id": leave["student_id"], "status": "leave",
             "note": "family"}]})
    assert marked.status_code == 200, marked.text
    assert marked.json()["counts"]["present"] == 2
    assert marked.json()["counts"]["late"] == 1
    assert marked.json()["counts"]["leave"] == 1
    assert marked.json()["status"] == "draft"  # save-draft semantics

    submitted = client.post(
        f"/v1/attendance/sessions/{session['id']}/submit", headers=teacher)
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "submitted"
    assert submitted.json()["submitted_at"]

    # Marks are frozen after submit.
    frozen = client.post(
        f"/v1/attendance/sessions/{session['id']}/marks", headers=teacher,
        json={"mark_all_present": True})
    assert frozen.status_code == 409

    locked = client.post(
        f"/v1/attendance/sessions/{session['id']}/lock", headers=admin)
    assert locked.status_code == 200 and locked.json()["status"] == "locked"
    relock = client.post(
        f"/v1/attendance/sessions/{session['id']}/lock", headers=admin)
    assert relock.status_code == 200  # idempotent

    # A draft cannot be locked; teacher cannot lock at all.
    draft = _session(client, teacher, sid, _future(31)).json()
    assert client.post(f"/v1/attendance/sessions/{draft['id']}/lock",
                       headers=admin).status_code == 409
    assert client.post(f"/v1/attendance/sessions/{session['id']}/lock",
                       headers=teacher).status_code == 403


def test_submit_validation_unmarked_then_ok(client, admin, teacher):
    sid, students = _roster(client, admin)
    session = _session(client, teacher, sid).json()
    client.post(f"/v1/attendance/sessions/{session['id']}/save-draft",
                headers=teacher,
                json={"marks": [{"student_id": students[0]["student_id"],
                                 "status": "present"}]})
    rejected = client.post(
        f"/v1/attendance/sessions/{session['id']}/submit", headers=teacher)
    assert rejected.status_code == 422
    unmarked = rejected.json()["error"]["field_errors"]["unmarked_student_ids"]
    assert set(unmarked) == {s["student_id"] for s in students[1:]}
    # Still draft, no notifications leaked by the failed submit.
    assert client.get(f"/v1/attendance/sessions/{session['id']}",
                      headers=teacher).json()["status"] == "draft"

    client.post(f"/v1/attendance/sessions/{session['id']}/mark-all-present",
                headers=teacher, json={"marks": []})
    assert client.post(f"/v1/attendance/sessions/{session['id']}/submit",
                       headers=teacher).status_code == 200


def test_bulk_mark_validation(client, admin, teacher):
    sid, students = _roster(client, admin)
    _vb, vb_students = _roster(client, admin, "V", "B")
    session = _session(client, teacher, sid).json()
    not_enrolled = client.post(
        f"/v1/attendance/sessions/{session['id']}/marks", headers=teacher,
        json={"marks": [{"student_id": vb_students[0]["student_id"],
                         "status": "present"}]})
    assert not_enrolled.status_code == 422
    duplicate = client.post(
        f"/v1/attendance/sessions/{session['id']}/marks", headers=teacher,
        json={"marks": [{"student_id": students[0]["student_id"],
                         "status": "present"},
                        {"student_id": students[0]["student_id"],
                         "status": "absent"}]})
    assert duplicate.status_code == 422
    bad_status = client.post(
        f"/v1/attendance/sessions/{session['id']}/marks", headers=teacher,
        json={"marks": [{"student_id": students[0]["student_id"],
                         "status": "sleepy"}]})
    assert bad_status.status_code == 422


def test_absence_notifications_linked_guardian_only_and_idempotent(
        client, admin, teacher, guardian, guardian2, student):
    _sid, _students, absent, submitted = _submit_with_absent(
        client, teacher, admin)
    guardian_notes = _notifications(client, guardian, "attendance_absence")
    assert len(guardian_notes) == 1
    note = guardian_notes[0]
    assert note["student_id"] == absent["student_id"]
    assert note["related_type"] == "attendance_session"
    assert note["related_id"] == submitted["id"]
    assert note["delivery_status"] == "push_disabled"  # no fake push
    assert note["is_read"] is False
    # Unlinked guardian gets nothing; the student gets their own alert.
    assert _notifications(client, guardian2, "attendance_absence") == []
    assert len(_notifications(client, student, "attendance_absence")) == 1

    # Idempotent re-submit: same state, no duplicate notifications.
    again = client.post(
        f"/v1/attendance/sessions/{submitted['id']}/submit", headers=teacher)
    assert again.status_code == 200
    assert again.json()["status"] == "submitted"
    assert len(_notifications(client, guardian, "attendance_absence")) == 1

    # Inbox read flow + unread count + other user's notification is 404.
    assert client.get("/v1/notifications/unread-count",
                      headers=guardian).json()["unread_count"] == 1
    assert client.post(f"/v1/notifications/{note['id']}/read",
                       headers=guardian2).status_code == 404
    read = client.post(f"/v1/notifications/{note['id']}/read",
                       headers=guardian)
    assert read.status_code == 200 and read.json()["is_read"] is True
    assert client.get("/v1/notifications/unread-count",
                      headers=guardian).json()["unread_count"] == 0
    unread = client.get("/v1/notifications", headers=guardian,
                        params={"unread": True}).json()
    assert unread["notifications"] == []


def test_admin_unlock_correction_and_audit(
        client, admin, teacher, guardian):
    _sid, _students, absent, submitted = _submit_with_absent(
        client, teacher, admin)
    session_id = submitted["id"]
    client.post(f"/v1/attendance/sessions/{session_id}/lock", headers=admin)

    corrected = client.post(
        f"/v1/attendance/sessions/{session_id}/corrections", headers=admin,
        json={"reason": "guardian confirmed late arrival",
              "marks": [{"student_id": absent["student_id"],
                         "status": "late"}]})
    assert corrected.status_code == 200, corrected.text
    assert corrected.json()["status"] == "locked"  # status unchanged
    assert corrected.json()["counts"]["absent"] == 0
    assert corrected.json()["counts"]["late"] == 1

    events = client.get("/v1/admin/audit", headers=admin,
                        params={"limit": 50}).json()["events"]
    correction = next(e for e in events
                      if e["action"] == "attendance.correction")
    assert correction["metadata"]["reason"] == \
        "guardian confirmed late arrival"
    assert correction["metadata"]["before"] == {absent["student_id"]: "absent"}
    assert correction["metadata"]["after"] == {absent["student_id"]: "late"}

    # Unlock requires a reason; locked -> submitted -> draft.
    assert client.post(f"/v1/attendance/sessions/{session_id}/unlock",
                       headers=admin, json={}).status_code == 422
    unlocked = client.post(f"/v1/attendance/sessions/{session_id}/unlock",
                           headers=admin, json={"reason": "recheck"})
    assert unlocked.json()["status"] == "submitted"
    reopened = client.post(f"/v1/attendance/sessions/{session_id}/unlock",
                           headers=admin, json={"reason": "teacher edit"})
    assert reopened.json()["status"] == "draft"
    # Correction on a draft is the wrong tool.
    assert client.post(
        f"/v1/attendance/sessions/{session_id}/corrections", headers=admin,
        json={"reason": "x", "marks": [
            {"student_id": absent["student_id"], "status": "present"}]}
    ).status_code == 409
    # Resubmit after unlock does not duplicate the absence notification
    # (student is now late, so no new absence either).
    assert client.post(f"/v1/attendance/sessions/{session_id}/submit",
                       headers=teacher).status_code == 200
    assert len(_notifications(client, guardian, "attendance_absence")) == 1


def test_attendance_authz_matrix(client, admin, teacher, guardian, guardian2,
                                 student, accounts, principal):
    sid, students = _roster(client, admin)
    teacher2 = headers(client, "teacher2@demo.msd")  # assigned V-B only
    session = _session(client, teacher, sid).json()

    # Unassigned teacher: register invisible (404), pending scoped to V-B.
    assert client.post("/v1/attendance/sessions", headers=teacher2,
                       json={"section_id": sid,
                             "date": _future()}).status_code == 404
    assert client.get(f"/v1/attendance/sessions/{session['id']}",
                      headers=teacher2).status_code == 404
    pending2 = client.get("/v1/attendance/pending",
                          headers=teacher2).json()["pending"]
    assert {p["grade"] for p in pending2} == {"V"}

    # Guardian: own child ok, other child 404; student peer 404.
    mine = client.get("/v1/me/children", headers=guardian).json()["children"]
    own = next(c for c in mine if c["grade"] == "VIII")
    assert client.get(f"/v1/attendance/students/{own['student_id']}",
                      headers=guardian).status_code == 200
    other = client.get("/v1/me/children",
                       headers=guardian2).json()["children"][0]
    assert client.get(f"/v1/attendance/students/{other['student_id']}",
                      headers=guardian).status_code == 404
    assert client.get(f"/v1/attendance/students/{other['student_id']}",
                      headers=student).status_code == 404
    assert client.get("/v1/attendance/me", headers=student).status_code == 200
    assert client.get("/v1/attendance/me", headers=guardian).status_code == 403

    # Inactive guardian link loses attendance (and grade-notice) access.
    links = client.get("/v1/admin/guardian-links", headers=admin,
                       params={"student_id": own["student_id"]}).json()
    client.patch(f"/v1/admin/guardian-links/{links['guardian_links'][0]['id']}",
                 headers=admin, json={"status": "inactive"})
    assert client.get(f"/v1/attendance/students/{own['student_id']}",
                      headers=guardian).status_code == 404

    # Accounts: no attendance anywhere.
    assert client.get("/v1/attendance/pending",
                      headers=accounts).status_code == 403
    assert client.get(f"/v1/attendance/students/{own['student_id']}",
                      headers=accounts).status_code == 403
    assert client.get(f"/v1/attendance/sessions/{session['id']}",
                      headers=accounts).status_code == 403
    assert client.get("/v1/admin/attendance/overview",
                      headers=accounts).status_code == 403

    # Principal: read-only oversight, every write denied.
    assert client.get("/v1/admin/attendance/overview",
                      headers=principal).status_code == 200
    assert client.get(f"/v1/attendance/sessions/{session['id']}",
                      headers=principal).status_code == 200
    assert client.post("/v1/attendance/sessions", headers=principal,
                       json={"section_id": sid,
                             "date": _future(32)}).status_code == 403
    assert client.post(f"/v1/attendance/sessions/{session['id']}/submit",
                       headers=principal).status_code == 403
    assert client.post("/v1/notices", headers=principal,
                       json={"title": "x"}).status_code == 403
    assert client.post("/v1/calendar/events", headers=principal, json={
        "title": "x", "starts_at": "2027-01-01T09:00:00Z",
        "ends_at": "2027-01-01T10:00:00Z"}).status_code == 403

    # Tampered ids are 404 without leaking existence.
    fake = str(uuid.uuid4())
    assert client.get(f"/v1/attendance/sessions/{fake}",
                      headers=admin).status_code == 404
    assert client.get(f"/v1/attendance/students/{fake}",
                      headers=admin).status_code == 404
    assert client.get(f"/v1/notices/{fake}", headers=admin).status_code == 404
    assert client.get(f"/v1/calendar/events/{fake}",
                      headers=admin).status_code == 404


def test_summary_percentage_arithmetic_and_null(client, admin):
    sid, _students = _roster(client, admin, "VIII", "B")
    created = client.post("/v1/admin/students", headers=admin, json={
        "display_name": "Summary Test", "identifier": "summary@demo.msd",
        "admission_no": "MSD9001", "section_id": sid})
    assert created.status_code == 201, created.text
    student_id = created.json()["person"]["student_id"]

    before = client.get(f"/v1/attendance/students/{student_id}",
                        headers=admin).json()
    assert before["summary"]["total"] == 0
    assert before["summary"]["percentage"] is None  # explicit, not 0/100
    assert before["records"] == []

    for offset, status in enumerate(
            ["present", "late", "absent", "leave"], start=40):
        session = _session(client, admin, sid, _future(offset)).json()
        client.post(f"/v1/attendance/sessions/{session['id']}/mark-all-present",
                    headers=admin,
                    json={"marks": [{"student_id": student_id,
                                     "status": status}]})
        assert client.post(
            f"/v1/attendance/sessions/{session['id']}/submit",
            headers=admin).status_code == 200

    after = client.get(f"/v1/attendance/students/{student_id}",
                       headers=admin).json()
    assert after["summary"] == {"present": 1, "absent": 1, "late": 1,
                                "leave": 1, "total": 4, "denominator": 4,
                                "percentage": 50.0}  # (1+1)/4
    assert len(after["records"]) == 4
    # Date-range filter narrows both records and summary.
    ranged = client.get(f"/v1/attendance/students/{student_id}",
                        headers=admin,
                        params={"from": _future(40), "to": _future(41)}).json()
    assert ranged["summary"]["total"] == 2
    assert ranged["summary"]["percentage"] == 100.0


def test_pending_and_overview_seeded_today(client, admin, teacher):
    pending = client.get("/v1/attendance/pending", headers=teacher).json()
    assert len(pending["pending"]) == 1
    assert pending["pending"][0]["grade"] == "VIII"
    assert pending["pending"][0]["status"] == "draft"  # seeded today draft
    overview = client.get("/v1/admin/attendance/overview",
                          headers=admin).json()
    assert overview["totals"] == {"sections": 3, "submitted": 0, "locked": 0,
                                  "draft": 1, "not_started": 2,
                                  "submitted_or_locked": 0, "pending": 3}
    sid, _ = _roster(client, admin)
    summary = client.get(f"/v1/attendance/sections/{sid}/summary",
                         headers=teacher).json()
    assert summary["status"] == "draft"
    assert summary["counts"]["unmarked"] == 4


# ----------------------------------------------------------------- notices
def test_notice_visibility_matrix_seeded(client, admin, teacher, guardian,
                                         guardian2, student, accounts):
    def titles(hdrs):
        return {n["title"] for n in
                client.get("/v1/notices", headers=hdrs).json()["notices"]}

    guardian_titles = titles(guardian)
    assert "Welcome to the MSD demo portal (synthetic)" in guardian_titles
    assert "Grade VIII demo assessment week" in guardian_titles
    assert "VIII-A demo class reminder" in guardian_titles
    assert "Guardian demo update" in guardian_titles
    assert len(guardian_titles) == 4

    student_titles = titles(student)
    assert "Guardian demo update" not in student_titles
    assert len(student_titles) == 3

    # Guardian of a VIII-B child: grade yes, VIII-A section no.
    guardian2_titles = titles(guardian2)
    assert "Grade VIII demo assessment week" in guardian2_titles
    assert "VIII-A demo class reminder" not in guardian2_titles

    assert titles(accounts) == {"Welcome to the MSD demo portal (synthetic)"}
    teacher_titles = titles(teacher)
    assert "VIII-A demo class reminder" in teacher_titles
    assert "Guardian demo update" not in teacher_titles

    # Draft is invisible in inboxes, visible in the admin list.
    for hdrs in (guardian, student, teacher, accounts):
        assert "Draft demo notice (not published)" not in titles(hdrs)
    admin_list = client.get("/v1/admin/notices", headers=admin).json()["notices"]
    assert len(admin_list) == 5
    draft = next(n for n in admin_list if n["status"] == "draft")
    assert client.get(f"/v1/notices/{draft['id']}",
                      headers=student).status_code == 404
    # Pinned whole-school notice sorts first in the inbox.
    inbox = client.get("/v1/notices", headers=guardian).json()["notices"]
    assert inbox[0]["pinned"] is True


def test_notice_read_ack_and_expiry_scheduling(client, admin, guardian):
    inbox = client.get("/v1/notices", headers=guardian).json()
    assert inbox["unread_count"] == 4
    ack_notice = next(n for n in inbox["notices"] if n["requires_ack"])
    acked = client.post(f"/v1/notices/{ack_notice['id']}/ack",
                        headers=guardian)
    assert acked.status_code == 200
    assert acked.json()["is_read"] is True
    assert acked.json()["acknowledged_at"]
    other = next(n for n in inbox["notices"] if n["id"] != ack_notice["id"])
    assert client.post(f"/v1/notices/{other['id']}/read",
                       headers=guardian).json()["is_read"] is True
    after = client.get("/v1/notices", headers=guardian).json()
    assert after["unread_count"] == 2
    unread_only = client.get("/v1/notices", headers=guardian,
                             params={"unread": True}).json()["notices"]
    assert len(unread_only) == 2

    now = datetime.now(timezone.utc)
    expired = client.post("/v1/notices", headers=admin, json={
        "title": "Expired demo", "publish": True,
        "publish_at": (now - timedelta(days=2)).isoformat(),
        "expires_at": (now - timedelta(days=1)).isoformat()})
    assert expired.status_code == 201
    scheduled = client.post("/v1/notices", headers=admin, json={
        "title": "Scheduled demo", "publish": True,
        "publish_at": (now + timedelta(days=2)).isoformat()})
    assert scheduled.status_code == 201
    assert scheduled.json()["is_scheduled"] is True
    titles = {n["title"] for n in
              client.get("/v1/notices", headers=guardian).json()["notices"]}
    assert "Expired demo" not in titles
    assert "Scheduled demo" not in titles
    admin_list = client.get("/v1/admin/notices", headers=admin).json()["notices"]
    expired_row = next(n for n in admin_list if n["title"] == "Expired demo")
    assert expired_row["is_expired"] is True


def test_teacher_notice_section_scope(client, admin, teacher, guardian2,
                                      student):
    sid, _ = _roster(client, admin)
    vb_id, _ = _roster(client, admin, "V", "B")
    # Own assigned section: create draft -> edit -> publish.
    created = client.post("/v1/notices", headers=teacher, json={
        "title": "VIII-A homework reminder", "body": "demo",
        "audience_type": "section", "audience_ref": sid})
    assert created.status_code == 201, created.text
    notice_id = created.json()["id"]
    assert created.json()["status"] == "draft"
    patched = client.patch(f"/v1/notices/{notice_id}", headers=teacher,
                           json={"body": "updated demo"})
    assert patched.status_code == 200
    published = client.post(f"/v1/notices/{notice_id}/publish",
                            headers=teacher)
    assert published.status_code == 200
    assert published.json()["status"] == "published"
    # Published notices are frozen.
    assert client.patch(f"/v1/notices/{notice_id}", headers=teacher,
                        json={"body": "nope"}).status_code == 409

    student_titles = {n["title"] for n in
                      client.get("/v1/notices", headers=student).json()["notices"]}
    assert "VIII-A homework reminder" in student_titles
    guardian2_titles = {n["title"] for n in
                        client.get("/v1/notices", headers=guardian2).json()["notices"]}
    assert "VIII-A homework reminder" not in guardian2_titles
    # Publish notified the section audience in-app, exactly once.
    assert len(_notifications(client, student, "notice")) == 1
    client.post(f"/v1/notices/{notice_id}/publish", headers=teacher)
    assert len(_notifications(client, student, "notice")) == 1

    # Scope enforcement: whole-school/grade forbidden, other section 404.
    assert client.post("/v1/notices", headers=teacher,
                       json={"title": "x"}).status_code == 403
    grades = client.get("/v1/admin/grades", headers=admin).json()["items"]
    grade_viii = next(g["id"] for g in grades if g["name"] == "VIII")
    assert client.post("/v1/notices", headers=teacher, json={
        "title": "x", "audience_type": "grade",
        "audience_ref": grade_viii}).status_code == 403
    assert client.post("/v1/notices", headers=teacher, json={
        "title": "x", "audience_type": "section",
        "audience_ref": vb_id}).status_code == 404
    assert client.post("/v1/notices", headers=student,
                       json={"title": "x"}).status_code == 403
    # Admin may publish to a grade; unknown audience id is 404.
    assert client.post("/v1/notices", headers=admin, json={
        "title": "Grade notice", "audience_type": "grade",
        "audience_ref": grade_viii, "publish": True}).status_code == 201
    assert client.post("/v1/notices", headers=admin, json={
        "title": "x", "audience_type": "grade",
        "audience_ref": str(uuid.uuid4())}).status_code == 404
    authored = client.get("/v1/notices/authored",
                          headers=teacher).json()["notices"]
    assert {n["title"] for n in authored} >= {"VIII-A homework reminder",
                                              "VIII-A demo class reminder"}


# ---------------------------------------------------------------- calendar
def test_calendar_scoping_range_and_crud(client, admin, teacher, guardian,
                                         student, accounts, principal):
    def titles(hdrs, **params):
        return {e["title"] for e in client.get(
            "/v1/calendar/events", headers=hdrs,
            params=params).json()["events"]}

    guardian_titles = titles(guardian)
    assert "Demo whole-school assembly" in guardian_titles
    assert "Grade VIII demo science exhibition" in guardian_titles
    assert "VIII-A demo parent-teacher meeting" in guardian_titles
    assert "Demo staff briefing" not in guardian_titles
    assert "Demo staff briefing" in titles(teacher)
    # accounts is a staff role: whole-school + staff events only.
    assert titles(accounts) == {"Demo whole-school assembly",
                                "Demo staff briefing"}

    # Range filter: a window far in the future excludes seeded events.
    far = (datetime.now(timezone.utc) + timedelta(days=90)).isoformat()
    far_to = (datetime.now(timezone.utc) + timedelta(days=120)).isoformat()
    assert titles(guardian, **{"from": far, "to": far_to}) == set()
    assert client.get("/v1/calendar/events", headers=guardian,
                      params={"from": far_to, "to": far}).status_code == 422

    # Admin creates a V-B section event: guardian (V-B child) sees it,
    # VIII-A student does not. Draft stays admin/principal-only.
    vb_id, _ = _roster(client, admin, "V", "B")
    starts = datetime.now(timezone.utc) + timedelta(days=2)
    created = client.post("/v1/calendar/events", headers=admin, json={
        "title": "V-B demo picnic", "audience_type": "section",
        "audience_ref": vb_id, "starts_at": starts.isoformat(),
        "ends_at": (starts + timedelta(hours=2)).isoformat(),
        "location": "Playground"})
    assert created.status_code == 201, created.text
    assert "V-B demo picnic" in titles(guardian)
    assert "V-B demo picnic" not in titles(student)
    assert len(_notifications(client, guardian, "calendar")) == 1

    draft = client.post("/v1/calendar/events", headers=admin, json={
        "title": "Draft demo event", "status": "draft",
        "starts_at": starts.isoformat(),
        "ends_at": (starts + timedelta(hours=1)).isoformat()})
    draft_id = draft.json()["id"]
    assert "Draft demo event" not in titles(student)
    assert "Draft demo event" in titles(principal)
    assert client.get(f"/v1/calendar/events/{draft_id}",
                      headers=student).status_code == 404

    patched = client.patch(f"/v1/calendar/events/{created.json()['id']}",
                           headers=admin, json={"location": "Main ground"})
    assert patched.json()["location"] == "Main ground"
    assert client.patch(f"/v1/calendar/events/{created.json()['id']}",
                        headers=teacher,
                        json={"location": "x"}).status_code == 403
    assert client.delete(f"/v1/calendar/events/{draft_id}",
                         headers=admin).status_code == 204
    bad_times = client.post("/v1/calendar/events", headers=admin, json={
        "title": "x", "starts_at": starts.isoformat(),
        "ends_at": starts.isoformat()})
    assert bad_times.status_code == 422


# --------------------------------------------------------------- dashboards
def test_dashboard_per_role(client, admin, teacher, guardian, student,
                            accounts, principal):
    student_dash = client.get("/v1/dashboard", headers=student).json()
    assert student_dash["role"] == "student"
    assert student_dash["attendance"]["total"] == 10  # seeded history
    assert student_dash["attendance"]["percentage"] is not None
    assert isinstance(student_dash["today_timetable"], list)
    assert student_dash["unread_notices"] == 3
    assert len(student_dash["latest_notices"]) == 3
    assert 1 <= len(student_dash["upcoming_events"]) <= 3
    assert student_dash["unread_notifications"] == 0

    guardian_dash = client.get("/v1/dashboard", headers=guardian).json()
    assert len(guardian_dash["children"]) == 2
    for child in guardian_dash["children"]:
        assert child["attendance"]["total"] == 10
        assert "today_timetable" in child
    assert guardian_dash["unread_notices"] == 4

    teacher_dash = client.get("/v1/dashboard", headers=teacher).json()
    assert len(teacher_dash["assigned_sections"]) == 1
    assert teacher_dash["assigned_sections"][0]["grade"] == "VIII"
    assert len(teacher_dash["pending_attendance"]) == 1
    assert teacher_dash["pending_attendance"][0]["status"] == "draft"
    assert isinstance(teacher_dash["today_timetable"], list)

    admin_dash = client.get("/v1/dashboard", headers=admin).json()
    assert admin_dash["students"] == 12
    assert admin_dash["attendance_today"]["pending"] == 3
    assert admin_dash["attendance_today"]["draft"] == 1
    assert admin_dash["notices"] == {"published": 4, "drafts": 1}
    assert admin_dash["read_only"] is False

    principal_dash = client.get("/v1/dashboard", headers=principal).json()
    assert principal_dash["read_only"] is True
    assert principal_dash["attendance_today"]["sections"] == 3

    accounts_dash = client.get("/v1/dashboard", headers=accounts).json()
    assert accounts_dash["role"] == "accounts"
    assert "attendance_today" not in accounts_dash
    assert "children" not in accounts_dash
    assert accounts_dash["students"] == 12


def test_seed_m3_idempotent(client):
    db = client.session_factory()
    try:
        def counts():
            return {
                "sessions": db.scalar(select(func.count()).select_from(
                    AttendanceSession)),
                "notices": db.scalar(select(func.count()).select_from(Notice)),
                "events": db.scalar(select(func.count()).select_from(
                    CalendarEvent)),
                "notifications": db.scalar(select(func.count()).select_from(
                    Notification)),
            }
        before = counts()
        assert before == {"sessions": 31, "notices": 5, "events": 4,
                          "notifications": 0}  # 30 history + today draft
        seed_demo(db)
        seed_demo(db)
        assert counts() == before
    finally:
        db.close()

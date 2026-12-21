"""M4 backend: homework lifecycle/authz, marks validation + workflow,
publication snapshot/correction versioning, report-card arithmetic,
dashboard aggregates, seed idempotency."""
import uuid
from datetime import timedelta

from sqlalchemy import func, select

from app.models import (Assessment, AssessmentType, GradeBand, Homework,
                        HomeworkStudentStatus, MarkEntry, Notification,
                        PublishedMark, ResultPublication)
from app.modules.scope import school_today
from app.seed import seed_demo
from tests.conftest import headers, section_id


def _subject_id(client, admin, name="Mathematics"):
    items = client.get("/v1/admin/subjects", headers=admin).json()["items"]
    return next(s["id"] for s in items if s["name"] == name)


def _roster(client, admin, grade="VIII", name="A"):
    sid = section_id(client, admin, grade, name)
    students = client.get(f"/v1/classes/{sid}/roster",
                          headers=admin).json()["students"]
    return sid, {s["admission_no"]: s for s in students}


def _type_id(client, hdrs, code="UNIT_TEST"):
    items = client.get("/v1/assessment-types",
                       headers=hdrs).json()["assessment_types"]
    return next(t["id"] for t in items if t["code"] == code)


def _due(days):
    return (school_today() + timedelta(days=days)).isoformat()


def _create_homework(client, hdrs, sid, subject_id, publish=False,
                     submission_type="offline", due_days=3,
                     title="Test homework"):
    response = client.post("/v1/homework", headers=hdrs, json={
        "section_id": sid, "subject_id": subject_id, "title": title,
        "description": "Do the exercises.", "due_date": _due(due_days),
        "submission_type": submission_type, "publish": publish})
    assert response.status_code == 201, response.text
    return response.json()


def _create_assessment(client, hdrs, sid, subject_id, max_marks=25,
                       title="Test assessment", term_id=None):
    payload = {"section_id": sid, "subject_id": subject_id,
               "assessment_type_id": _type_id(client, hdrs),
               "title": title, "max_marks": max_marks}
    if term_id:
        payload["term_id"] = term_id
    response = client.post("/v1/assessments", headers=hdrs, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _put_marks(client, hdrs, assessment_id, marks):
    return client.put(f"/v1/assessments/{assessment_id}/marks",
                      headers=hdrs, json={"marks": marks})


def _publish_flow(client, teacher, admin, assessment_id):
    submitted = client.post(
        f"/v1/assessments/{assessment_id}/submit-review", headers=teacher)
    assert submitted.status_code == 200, submitted.text
    approved = client.post(f"/v1/assessments/{assessment_id}/approve",
                           headers=admin)
    assert approved.status_code == 200, approved.text
    published = client.post(f"/v1/assessments/{assessment_id}/publish",
                            headers=admin)
    assert published.status_code == 200, published.text
    return published.json()


def _notifications(client, hdrs, category):
    return client.get("/v1/notifications", headers=hdrs,
                      params={"category": category}).json()["notifications"]


# ----------------------------------------------------------------- homework
def test_homework_lifecycle_publish_done_overdue_archive(
        client, admin, teacher, guardian, guardian2, student):
    sid, roster = _roster(client, admin)
    maths = _subject_id(client, admin)
    draft = _create_homework(client, teacher, sid, maths, due_days=-1)
    assert draft["status"] == "draft"
    assert draft["attachments"] == []
    assert draft["attachments_status"] == "disabled_no_storage"
    assert draft["completion"] == {"total": 4, "done": 0, "pending": 4,
                                   "overdue": 0}
    # Draft invisible to student/guardian.
    assert client.get(f"/v1/homework/{draft['id']}",
                      headers=student).status_code == 404
    assert draft["id"] not in {h["id"] for h in client.get(
        "/v1/homework/me", headers=student).json()["homework"]}

    published = client.post(f"/v1/homework/{draft['id']}/publish",
                            headers=teacher)
    assert published.status_code == 200
    assert published.json()["status"] == "published"
    assert published.json()["is_overdue"] is True  # due yesterday
    # In-app notification to section families, not other guardians;
    # idempotent re-publish creates no duplicates.
    assert len(_notifications(client, student, "homework")) == 1
    assert len(_notifications(client, guardian, "homework")) == 1
    assert _notifications(client, guardian2, "homework") == []
    client.post(f"/v1/homework/{draft['id']}/publish", headers=teacher)
    assert len(_notifications(client, student, "homework")) == 1

    mine = client.get("/v1/homework/me", headers=student,
                      params={"status": "overdue"}).json()["homework"]
    assert draft["id"] in {h["id"] for h in mine}
    entry = next(h for h in mine if h["id"] == draft["id"])
    assert entry["student_status"]["status"] == "pending"
    assert entry["student_status"]["is_overdue"] is True

    done = client.post(f"/v1/homework/{draft['id']}/done", headers=student)
    assert done.status_code == 200
    assert done.json()["student_status"]["status"] == "done"
    assert done.json()["student_status"]["is_overdue"] is False
    assert done.json()["student_status"]["is_late"] is True  # after due
    # Teacher completion counts + per-student list.
    detail = client.get(f"/v1/homework/{draft['id']}",
                        headers=teacher).json()
    assert detail["completion"] == {"total": 4, "done": 1, "pending": 3,
                                    "overdue": 3}
    aarav = next(s for s in detail["students"]
                 if s["admission_no"] == "MSD1001")
    assert aarav["status"] == "done"
    # Guardian sees linked child's status; cannot mark done for them.
    child_view = client.get(
        f"/v1/homework/students/{roster['MSD1001']['student_id']}",
        headers=guardian).json()["homework"]
    assert next(h for h in child_view
                if h["id"] == draft["id"])["student_status"]["status"] \
        == "done"
    assert client.post(f"/v1/homework/{draft['id']}/done",
                       headers=guardian).status_code == 403

    # Undo, edit due date (audited), archive hides from student list.
    undone = client.post(f"/v1/homework/{draft['id']}/pending",
                         headers=student)
    assert undone.json()["student_status"]["status"] == "pending"
    patched = client.patch(f"/v1/homework/{draft['id']}", headers=teacher,
                           json={"due_date": _due(4)})
    assert patched.status_code == 200
    assert patched.json()["is_overdue"] is False
    events = client.get("/v1/admin/audit", headers=admin,
                        params={"limit": 50}).json()["events"]
    update = next(e for e in events if e["action"] == "homework.update")
    assert update["metadata"]["after"]["due_date"] == _due(4)
    # Published homework cannot be hard-deleted, only archived.
    assert client.delete(f"/v1/homework/{draft['id']}",
                         headers=teacher).status_code == 409
    archived = client.post(f"/v1/homework/{draft['id']}/archive",
                           headers=teacher)
    assert archived.json()["status"] == "archived"
    assert draft["id"] not in {h["id"] for h in client.get(
        "/v1/homework/me", headers=student).json()["homework"]}
    assert client.patch(f"/v1/homework/{draft['id']}", headers=teacher,
                        json={"title": "x"}).status_code == 409

    # Draft delete works for the author.
    throwaway = _create_homework(client, teacher, sid, maths,
                                 title="Throwaway")
    assert client.delete(f"/v1/homework/{throwaway['id']}",
                         headers=teacher).status_code == 204
    assert client.get(f"/v1/homework/{throwaway['id']}",
                      headers=teacher).status_code == 404


def test_homework_text_submission_and_offline_rejection(
        client, admin, teacher, student, guardian):
    sid, _roster_map = _roster(client, admin)
    maths = _subject_id(client, admin)
    text_hw = _create_homework(client, teacher, sid, maths, publish=True,
                               submission_type="text", title="Essay")
    submitted = client.post(f"/v1/homework/{text_hw['id']}/submit",
                            headers=student, json={"text": "My answer."})
    assert submitted.status_code == 200, submitted.text
    status = submitted.json()["student_status"]
    assert status["status"] == "done"
    assert status["submission_text"] == "My answer."
    assert status["submission_version"] == 1
    assert status["submitted_at"]
    again = client.post(f"/v1/homework/{text_hw['id']}/submit",
                        headers=student, json={"text": "Revised answer."})
    assert again.json()["student_status"]["submission_version"] == 2
    # Teacher reads the submitted text in the roster.
    detail = client.get(f"/v1/homework/{text_hw['id']}",
                        headers=teacher).json()
    aarav = next(s for s in detail["students"]
                 if s["admission_no"] == "MSD1001")
    assert aarav["submission_text"] == "Revised answer."
    # Guardian cannot impersonate-submit (PRD PAR-03).
    assert client.post(f"/v1/homework/{text_hw['id']}/submit",
                       headers=guardian,
                       json={"text": "parent"}).status_code == 403
    # Offline homework rejects text submission; empty text is 422.
    offline = _create_homework(client, teacher, sid, maths, publish=True,
                               title="Offline work")
    assert client.post(f"/v1/homework/{offline['id']}/submit",
                       headers=student,
                       json={"text": "hi"}).status_code == 422
    assert client.post(f"/v1/homework/{text_hw['id']}/submit",
                       headers=student, json={"text": ""}).status_code == 422
    # File submission type does not exist (no storage) - schema rejects.
    rejected = client.post("/v1/homework", headers=teacher, json={
        "section_id": sid, "subject_id": maths, "title": "Upload",
        "due_date": _due(2), "submission_type": "file"})
    assert rejected.status_code == 422


def test_homework_authz_matrix(client, admin, teacher, guardian, guardian2,
                               student, accounts, principal):
    sid, roster = _roster(client, admin)
    maths = _subject_id(client, admin)
    science = _subject_id(client, admin, "Science")
    teacher2 = headers(client, "teacher2@demo.msd")  # V-B Maths only
    # Unassigned section -> 404; assigned section, unassigned subject -> 404.
    for hdrs, subject in ((teacher2, maths), (teacher, science)):
        assert client.post("/v1/homework", headers=hdrs, json={
            "section_id": sid, "subject_id": subject, "title": "Nope",
            "due_date": _due(2)}).status_code == 404
    hw = _create_homework(client, teacher, sid, maths, publish=True)
    assert client.get(f"/v1/homework/{hw['id']}",
                      headers=teacher2).status_code == 404
    assert client.patch(f"/v1/homework/{hw['id']}", headers=teacher2,
                        json={"title": "x"}).status_code == 404
    # Guardian other child / student peer -> 404.
    other_child = client.get("/v1/me/children",
                             headers=guardian2).json()["children"][0]
    assert client.get(
        f"/v1/homework/students/{other_child['student_id']}",
        headers=guardian).status_code == 404
    assert client.get(
        f"/v1/homework/students/{roster['MSD1002']['student_id']}",
        headers=student).status_code == 404
    assert client.get(
        f"/v1/homework/students/{roster['MSD1001']['student_id']}",
        headers=student).status_code == 200
    # Accounts: no homework anywhere. Principal: read-only.
    assert client.get("/v1/homework", headers=accounts).status_code == 403
    assert client.get(f"/v1/homework/{hw['id']}",
                      headers=accounts).status_code == 403
    assert client.get(f"/v1/homework/{hw['id']}",
                      headers=principal).status_code == 200
    assert client.post("/v1/homework", headers=principal, json={
        "section_id": sid, "subject_id": maths, "title": "Nope",
        "due_date": _due(2)}).status_code == 403
    assert client.post(f"/v1/homework/{hw['id']}/archive",
                       headers=principal).status_code == 403
    # Tampered id -> 404.
    assert client.get(f"/v1/homework/{uuid.uuid4()}",
                      headers=admin).status_code == 404


def test_seeded_homework_states_and_dashboards(
        client, admin, teacher, guardian, student, accounts):
    mine = client.get("/v1/homework/me", headers=student).json()["homework"]
    by_title = {h["title"]: h["student_status"] for h in mine}
    assert by_title["Algebra worksheet (demo)"]["status"] == "pending"
    assert by_title["Geometry problems (demo)"]["is_overdue"] is True
    assert by_title["Maths reflection (demo)"]["status"] == "done"
    assert "Draft: Trigonometry intro (demo)" not in by_title

    student_dash = client.get("/v1/dashboard", headers=student).json()
    assert student_dash["homework"] == {"pending": 2, "overdue": 1,
                                        "done": 1, "total": 3}
    assert student_dash["homework_pending"] == 2
    assert student_dash["latest_result"]["overall_percentage"] == 82.4
    assert student_dash["latest_result"]["overall_grade"] == "A"
    assert student_dash["latest_result"]["grade_bands_are_demo"] is True

    guardian_dash = client.get("/v1/dashboard", headers=guardian).json()
    children = {c["display_name"]: c for c in guardian_dash["children"]}
    assert children["Aarav Verma"]["homework"]["pending"] == 2
    assert children["Vihaan Verma"]["homework"] == {
        "pending": 1, "overdue": 0, "done": 1, "total": 2}
    assert children["Vihaan Verma"]["latest_result"][
        "overall_percentage"] == 77.33

    teacher_dash = client.get("/v1/dashboard", headers=teacher).json()
    assert teacher_dash["homework_summary"]["published"] == 3
    assert teacher_dash["homework_summary"]["drafts"] == 1
    assert teacher_dash["homework_summary"]["pending_submissions"] == 7
    assert teacher_dash["assessments"] == {"draft": 1, "submitted": 0,
                                           "approved": 0, "published": 1}

    admin_dash = client.get("/v1/dashboard", headers=admin).json()
    assert admin_dash["homework"] == {"draft": 1, "published": 5,
                                      "archived": 0}
    assert admin_dash["assessments_awaiting_approval"] == 1

    accounts_dash = client.get("/v1/dashboard", headers=accounts).json()
    assert "homework" not in accounts_dash
    assert "assessments" not in accounts_dash
    assert "latest_result" not in accounts_dash


# -------------------------------------------------------------------- marks
def test_marks_validation(client, admin, teacher):
    sid, roster = _roster(client, admin)
    _vb_sid, vb_roster = _roster(client, admin, "V", "B")
    maths = _subject_id(client, admin)
    assessment = _create_assessment(client, teacher, sid, maths)
    aarav = roster["MSD1001"]["student_id"]

    def bad(marks):
        response = _put_marks(client, teacher, assessment["id"], marks)
        assert response.status_code == 422, response.text

    bad([{"student_id": aarav, "marks_obtained": 26}])       # over max
    bad([{"student_id": aarav, "marks_obtained": -1}])       # negative
    bad([{"student_id": aarav, "absent": True,
          "marks_obtained": 0}])                             # absent != 0
    bad([{"student_id": aarav}])                             # missing
    bad([{"student_id": aarav, "absent": True, "exempt": True}])
    bad([{"student_id": aarav, "marks_obtained": 10},
         {"student_id": aarav, "marks_obtained": 11}])       # duplicate
    bad([{"student_id": vb_roster["MSD1009"]["student_id"],
          "marks_obtained": 10}])                            # not enrolled
    # A scored 0 is valid and distinct from absent.
    ok = _put_marks(client, teacher, assessment["id"], [
        {"student_id": aarav, "marks_obtained": 0},
        {"student_id": roster["MSD1002"]["student_id"], "absent": True},
        {"student_id": roster["MSD1003"]["student_id"], "exempt": True}])
    assert ok.status_code == 200, ok.text
    rows = {r["admission_no"]: r for r in ok.json()["marks"]}
    assert rows["MSD1001"]["state"] == "present"
    assert rows["MSD1001"]["marks_obtained"] == 0
    assert rows["MSD1001"]["percentage"] == 0.0
    assert rows["MSD1002"]["absent"] is True
    assert rows["MSD1002"]["marks_obtained"] is None
    assert rows["MSD1002"]["percentage"] is None
    assert rows["MSD1003"]["exempt"] is True
    assert ok.json()["entry_summary"] == {
        "total_students": 4, "entered": 3, "missing": 1,
        "absent": 1, "exempt": 1}


def test_marks_workflow_publish_and_visibility(
        client, admin, teacher, guardian, guardian2, student, principal):
    sid, roster = _roster(client, admin)
    maths = _subject_id(client, admin)
    assessment = _create_assessment(client, teacher, sid, maths,
                                    title="Workflow test")
    aid = assessment["id"]
    # Illegal transitions from draft.
    assert client.post(f"/v1/assessments/{aid}/approve",
                       headers=admin).status_code == 409
    assert client.post(f"/v1/assessments/{aid}/publish",
                       headers=admin).status_code == 409
    # Partial entry blocks submission, listing the missing students.
    _put_marks(client, teacher, aid, [
        {"student_id": roster["MSD1001"]["student_id"],
         "marks_obtained": 20}])
    rejected = client.post(f"/v1/assessments/{aid}/submit-review",
                           headers=teacher)
    assert rejected.status_code == 422
    missing = rejected.json()["error"]["field_errors"]["missing_student_ids"]
    assert set(missing) == {roster[k]["student_id"]
                            for k in ("MSD1002", "MSD1003", "MSD1004")}
    # Unpublished: invisible in student results/report card.
    assert aid not in {r["assessment_id"] for r in client.get(
        "/v1/results/me", headers=student).json()["results"]}

    _put_marks(client, teacher, aid, [
        {"student_id": roster["MSD1002"]["student_id"],
         "marks_obtained": 18},
        {"student_id": roster["MSD1003"]["student_id"], "absent": True},
        {"student_id": roster["MSD1004"]["student_id"],
         "marks_obtained": 23}])
    submitted = client.post(f"/v1/assessments/{aid}/submit-review",
                            headers=teacher)
    assert submitted.json()["status"] == "submitted"
    # Frozen for teacher edits; teacher/principal cannot approve/publish.
    assert _put_marks(client, teacher, aid, [
        {"student_id": roster["MSD1001"]["student_id"],
         "marks_obtained": 21}]).status_code == 409
    assert client.post(f"/v1/assessments/{aid}/approve",
                       headers=teacher).status_code == 403
    assert client.post(f"/v1/assessments/{aid}/approve",
                       headers=principal).status_code == 403
    assert client.post(f"/v1/assessments/{aid}/publish",
                       headers=principal).status_code == 403
    # Publish before approve is a conflict (separate steps).
    assert client.post(f"/v1/assessments/{aid}/publish",
                       headers=admin).status_code == 409
    assert client.post(f"/v1/assessments/{aid}/approve",
                       headers=admin).json()["status"] == "approved"
    published = client.post(f"/v1/assessments/{aid}/publish", headers=admin)
    assert published.json()["status"] == "published"
    assert published.json()["publication_version"] == 1
    # Idempotent re-publish: same version, no duplicate notifications.
    again = client.post(f"/v1/assessments/{aid}/publish", headers=admin)
    assert again.json()["publication_version"] == 1
    result_notes = _notifications(client, guardian, "result")
    assert len(result_notes) == 1
    assert "20" not in result_notes[0]["body"]  # no marks in preview
    assert len(_notifications(client, student, "result")) == 1
    assert _notifications(client, guardian2, "result") == []

    mine = {r["assessment_id"]: r for r in client.get(
        "/v1/results/me", headers=student).json()["results"]}
    assert mine[aid]["marks_obtained"] == 20
    assert mine[aid]["percentage"] == 80.0
    assert mine[aid]["publication_version"] == 1
    # Published marks are immutable through the draft endpoints.
    assert _put_marks(client, admin, aid, [
        {"student_id": roster["MSD1001"]["student_id"],
         "marks_obtained": 25}]).status_code == 409
    assert client.patch(f"/v1/assessments/{aid}", headers=admin,
                        json={"title": "x"}).status_code == 409


def test_assessment_return_flow(client, admin, teacher, principal):
    sid, roster = _roster(client, admin)
    maths = _subject_id(client, admin)
    assessment = _create_assessment(client, teacher, sid, maths,
                                    title="Return test")
    aid = assessment["id"]
    _put_marks(client, teacher, aid, [
        {"student_id": s["student_id"], "marks_obtained": 10}
        for s in roster.values()])
    client.post(f"/v1/assessments/{aid}/submit-review", headers=teacher)
    # Return requires remarks and admin.
    assert client.post(f"/v1/assessments/{aid}/return", headers=admin,
                       json={}).status_code == 422
    assert client.post(f"/v1/assessments/{aid}/return", headers=teacher,
                       json={"remarks": "fix"}).status_code == 403
    assert client.post(f"/v1/assessments/{aid}/return", headers=principal,
                       json={"remarks": "fix"}).status_code == 403
    returned = client.post(f"/v1/assessments/{aid}/return", headers=admin,
                           json={"remarks": "Recheck MSD1002."})
    assert returned.json()["status"] == "draft"
    assert returned.json()["return_remarks"] == "Recheck MSD1002."
    # Teacher can edit again and resubmit; remarks clear.
    assert _put_marks(client, teacher, aid, [
        {"student_id": roster["MSD1002"]["student_id"],
         "marks_obtained": 12}]).status_code == 200
    resubmitted = client.post(f"/v1/assessments/{aid}/submit-review",
                              headers=teacher)
    assert resubmitted.json()["status"] == "submitted"
    assert resubmitted.json()["return_remarks"] is None


def test_correction_versioning_and_audit(
        client, admin, teacher, student, principal):
    sid, roster = _roster(client, admin)
    maths = _subject_id(client, admin)
    assessment = _create_assessment(client, teacher, sid, maths,
                                    title="Correction test")
    aid = assessment["id"]
    _put_marks(client, teacher, aid, [
        {"student_id": s["student_id"], "marks_obtained": 10}
        for s in roster.values()])
    # Correction before publication is the wrong tool.
    assert client.post(f"/v1/assessments/{aid}/corrections", headers=admin,
                       json={"reason": "early", "marks": [
                           {"student_id": roster["MSD1001"]["student_id"],
                            "marks_obtained": 11}]}).status_code == 409
    _publish_flow(client, teacher, admin, aid)

    aarav = roster["MSD1001"]["student_id"]
    assert client.post(f"/v1/assessments/{aid}/corrections",
                       headers=teacher,
                       json={"reason": "typo", "marks": [
                           {"student_id": aarav,
                            "marks_obtained": 15}]}).status_code == 403
    assert client.post(f"/v1/assessments/{aid}/corrections",
                       headers=principal,
                       json={"reason": "typo", "marks": [
                           {"student_id": aarav,
                            "marks_obtained": 15}]}).status_code == 403
    assert client.post(f"/v1/assessments/{aid}/corrections", headers=admin,
                       json={"marks": [{"student_id": aarav,
                                         "marks_obtained": 15}]}
                       ).status_code == 422  # reason required
    corrected = client.post(f"/v1/assessments/{aid}/corrections",
                            headers=admin,
                            json={"reason": "Totalling error found.",
                                  "marks": [{"student_id": aarav,
                                             "marks_obtained": 15}]})
    assert corrected.status_code == 200, corrected.text
    assert corrected.json()["publication_version"] == 2
    assert corrected.json()["correction"] == {
        "version": 2, "reason": "Totalling error found."}
    # Student sees only the corrected snapshot.
    mine = {r["assessment_id"]: r for r in client.get(
        "/v1/results/me", headers=student).json()["results"]}
    assert mine[aid]["marks_obtained"] == 15
    assert mine[aid]["publication_version"] == 2
    # Prior version retained immutably for staff (incl. principal read).
    versions = client.get(f"/v1/assessments/{aid}/versions",
                          headers=principal).json()
    assert versions["current_version"] == 2
    assert [v["version"] for v in versions["versions"]] == [1, 2]
    v1 = {m["student_id"]: m for m in versions["versions"][0]["marks"]}
    v2 = {m["student_id"]: m for m in versions["versions"][1]["marks"]}
    assert v1[aarav]["marks_obtained"] == 10  # snapshot unchanged
    assert v2[aarav]["marks_obtained"] == 15
    assert versions["versions"][1]["is_correction"] is True
    assert versions["versions"][1]["correction_reason"] == \
        "Totalling error found."
    # Audit carries reason + before/after.
    events = client.get("/v1/admin/audit", headers=admin,
                        params={"limit": 50}).json()["events"]
    correction = next(e for e in events
                      if e["action"] == "assessment.correction")
    assert correction["metadata"]["reason"] == "Totalling error found."
    assert correction["metadata"]["before"][aarav]["marks_obtained"] == 10
    assert correction["metadata"]["after"][aarav]["marks_obtained"] == 15


def test_unpublished_seeded_invisible_and_assessment_authz(
        client, admin, teacher, guardian, guardian2, student, accounts,
        principal):
    # Seeded draft + submitted assessments never reach student/guardian.
    results = client.get("/v1/results/me", headers=student).json()["results"]
    titles = {r["title"] for r in results}
    assert titles == {"Unit Test 1 - Mathematics (demo)",
                      "Unit Test 1 - Science (demo)",
                      "Unit Test 1 - English (demo)"}
    card = client.get("/v1/report-cards/me", headers=student).json()
    assert card["published_assessments"] == 3
    # Staff surface closed to student/guardian/accounts.
    for hdrs in (student, guardian, accounts):
        assert client.get("/v1/assessments", headers=hdrs).status_code == 403
    seeded = client.get("/v1/assessments", headers=teacher).json()
    assert {a["title"] for a in seeded["assessments"]} == {
        "Unit Test 1 - Mathematics (demo)",
        "Class Test - Mathematics (demo draft)"}  # assigned pair only
    draft_id = next(a["id"] for a in seeded["assessments"]
                    if a["status"] == "draft")
    assert client.get(f"/v1/assessments/{draft_id}",
                      headers=student).status_code == 403

    sid, roster = _roster(client, admin)
    maths = _subject_id(client, admin)
    science = _subject_id(client, admin, "Science")
    teacher2 = headers(client, "teacher2@demo.msd")
    for hdrs, subject in ((teacher2, maths), (teacher, science)):
        assert client.post("/v1/assessments", headers=hdrs, json={
            "section_id": sid, "subject_id": subject,
            "assessment_type_id": _type_id(client, admin),
            "title": "Nope", "max_marks": 10}).status_code == 404
    # Cross-child / peer / accounts result access.
    other_child = client.get("/v1/me/children",
                             headers=guardian2).json()["children"][0]
    for path in (f"/v1/results/students/{other_child['student_id']}",
                 f"/v1/report-cards/students/{other_child['student_id']}"):
        assert client.get(path, headers=guardian).status_code == 404
        assert client.get(path, headers=accounts).status_code == 403
    peer = roster["MSD1002"]["student_id"]
    assert client.get(f"/v1/results/students/{peer}",
                      headers=student).status_code == 404
    assert client.get(f"/v1/report-cards/students/{peer}",
                      headers=student).status_code == 404
    # Principal reads all assessments; tampered ids 404.
    assert len(client.get("/v1/assessments",
                          headers=principal).json()["assessments"]) == 7
    fake = str(uuid.uuid4())
    assert client.get(f"/v1/assessments/{fake}",
                      headers=admin).status_code == 404
    assert client.get(f"/v1/report-cards/students/{fake}",
                      headers=admin).status_code == 404
    assert client.get("/v1/report-cards/me", headers=student,
                      params={"term_id": fake}).status_code == 404


# -------------------------------------------------------------- report card
def test_report_card_arithmetic_seeded(client, admin, guardian, student):
    card = client.get("/v1/report-cards/me", headers=student).json()
    assert card["term"]["name"] == "Term 2"
    subjects = {s["subject"]: s for s in card["subjects"]}
    assert subjects["Mathematics"]["marks_obtained"] == 21
    assert subjects["Mathematics"]["percentage"] == 84.0
    assert subjects["Science"]["percentage"] == 84.0
    assert subjects["English"]["percentage"] == 80.0
    assert subjects["English"]["grade"] == "A"  # 80.0 band edge inclusive
    assert card["total_marks_obtained"] == 103
    assert card["total_max_marks"] == 125
    assert card["overall_percentage"] == 82.4
    assert card["overall_grade"] == "A"
    assert card["grade_bands_are_demo"] is True
    assert "Demo grade bands" in card["grade_bands_note"]
    assert card["attendance"]["total"] == 10
    assert card["attendance_percentage"] is not None
    assert card["rank"] is None
    assert card["rank_status"] == "unavailable_policy_not_confirmed"

    # Kabir: absent in Science - excluded from numerator AND denominator.
    _sid, roster = _roster(client, admin)
    kabir = client.get(
        f"/v1/report-cards/students/{roster['MSD1003']['student_id']}",
        headers=admin).json()
    ksubjects = {s["subject"]: s for s in kabir["subjects"]}
    assert ksubjects["Science"]["absent_count"] == 1
    assert ksubjects["Science"]["marks_obtained"] is None
    assert ksubjects["Science"]["percentage"] is None
    assert ksubjects["Science"]["assessments"][0]["absent"] is True
    assert kabir["total_marks_obtained"] == 50   # 15 + 35, science excluded
    assert kabir["total_max_marks"] == 75        # 25 + 50, not 125
    assert kabir["overall_percentage"] == 66.67
    assert kabir["overall_grade"] == "C"

    # Guardian reads linked child's card (V-B child: 58/75).
    children = client.get("/v1/me/children",
                          headers=guardian).json()["children"]
    vihaan = next(c for c in children if c["grade"] == "V")
    vcard = client.get(f"/v1/report-cards/students/{vihaan['student_id']}",
                       headers=guardian).json()
    assert vcard["total_marks_obtained"] == 58
    assert vcard["total_max_marks"] == 75
    assert vcard["overall_percentage"] == 77.33
    assert vcard["overall_grade"] == "B"


def test_grade_band_edges_and_term_filter(client, admin, teacher, student):
    # Fresh term so seeded results do not pollute the arithmetic.
    years = client.get("/v1/admin/academic-years",
                       headers=admin).json()["items"]
    term = client.post("/v1/admin/terms", headers=admin, json={
        "academic_year_id": years[0]["id"], "name": "Edge Term"})
    assert term.status_code == 201, term.text
    term_id = term.json()["id"]
    sid, roster = _roster(client, admin)
    maths = _subject_id(client, admin)
    assessment = _create_assessment(client, teacher, sid, maths,
                                    max_marks=100, title="Edge test",
                                    term_id=term_id)
    _put_marks(client, teacher, assessment["id"], [
        {"student_id": roster["MSD1001"]["student_id"],
         "marks_obtained": 90},          # A+ lower edge
        {"student_id": roster["MSD1002"]["student_id"],
         "marks_obtained": 89.99},       # A upper edge
        {"student_id": roster["MSD1003"]["student_id"],
         "marks_obtained": 32.99},       # F upper edge
        {"student_id": roster["MSD1004"]["student_id"],
         "marks_obtained": 33}])         # E lower edge
    _publish_flow(client, teacher, admin, assessment["id"])
    expected = {"MSD1001": (90.0, "A+"), "MSD1002": (89.99, "A"),
                "MSD1003": (32.99, "F"), "MSD1004": (33.0, "E")}
    for admission, (pct, grade) in expected.items():
        card = client.get(
            f"/v1/report-cards/students/{roster[admission]['student_id']}",
            headers=admin, params={"term_id": term_id}).json()
        assert card["overall_percentage"] == pct, admission
        assert card["overall_grade"] == grade, admission
        assert card["published_assessments"] == 1
    # Default report still resolves to the latest published term (Term 2
    # seeded, since Edge Term has no dates and sorts older).
    default = client.get("/v1/report-cards/me", headers=student).json()
    assert default["term"]["name"] in ("Term 2", "Edge Term")
    assert default["published_assessments"] >= 1


def test_assessment_types_and_grade_bands_admin(
        client, admin, teacher, principal, accounts, student):
    types = client.get("/v1/assessment-types",
                       headers=teacher).json()["assessment_types"]
    assert {t["code"] for t in types} == {"UNIT_TEST", "TERM_EXAM",
                                          "CLASS_TEST"}
    assert all(t["is_demo"] for t in types)
    assert client.get("/v1/assessment-types",
                      headers=accounts).status_code == 403
    created = client.post("/v1/admin/assessment-types", headers=admin,
                          json={"name": "Project", "code": "PROJECT"})
    assert created.status_code == 201
    assert created.json()["is_demo"] is False
    assert client.post("/v1/admin/assessment-types", headers=admin,
                       json={"name": "Dup", "code": "PROJECT"}
                       ).status_code == 409
    assert client.post("/v1/admin/assessment-types", headers=principal,
                       json={"name": "Nope", "code": "NOPE"}
                       ).status_code == 403
    patched = client.patch(
        f"/v1/admin/assessment-types/{created.json()['id']}",
        headers=admin, json={"status": "inactive"})
    assert patched.json()["status"] == "inactive"
    assert "PROJECT" not in {t["code"] for t in client.get(
        "/v1/assessment-types", headers=teacher).json()["assessment_types"]}

    bands = client.get("/v1/admin/grade-bands", headers=principal).json()
    assert bands["grade_bands_are_demo"] is True
    assert [b["grade_label"] for b in bands["grade_bands"]] == [
        "A+", "A", "B", "C", "D", "E", "F"]
    assert client.get("/v1/admin/grade-bands",
                      headers=student).status_code == 403
    # Overlap and inverted ranges are rejected.
    assert client.post("/v1/admin/grade-bands", headers=admin, json={
        "grade_label": "X", "min_percentage": 85,
        "max_percentage": 95}).status_code == 422
    assert client.post("/v1/admin/grade-bands", headers=admin, json={
        "grade_label": "X", "min_percentage": 60,
        "max_percentage": 50}).status_code == 422
    assert client.post("/v1/admin/grade-bands", headers=principal, json={
        "grade_label": "X", "min_percentage": 0,
        "max_percentage": 1}).status_code == 403
    # Admin can retire a demo band and replace it with real config.
    band_a = next(b for b in bands["grade_bands"]
                  if b["grade_label"] == "A")
    retired = client.patch(f"/v1/admin/grade-bands/{band_a['id']}",
                           headers=admin, json={"status": "inactive"})
    assert retired.json()["status"] == "inactive"
    replaced = client.post("/v1/admin/grade-bands", headers=admin, json={
        "grade_label": "A2", "min_percentage": 80, "max_percentage": 89.99,
        "sort_order": 1})
    assert replaced.status_code == 201, replaced.text
    assert replaced.json()["is_demo"] is False


def test_seed_m4_idempotent(client):
    db = client.session_factory()
    try:
        def counts():
            return {
                "homework": db.scalar(select(func.count()).select_from(
                    Homework)),
                "homework_statuses": db.scalar(
                    select(func.count()).select_from(
                        HomeworkStudentStatus)),
                "types": db.scalar(select(func.count()).select_from(
                    AssessmentType)),
                "bands": db.scalar(select(func.count()).select_from(
                    GradeBand)),
                "assessments": db.scalar(select(func.count()).select_from(
                    Assessment)),
                "entries": db.scalar(select(func.count()).select_from(
                    MarkEntry)),
                "publications": db.scalar(
                    select(func.count()).select_from(ResultPublication)),
                "published_marks": db.scalar(
                    select(func.count()).select_from(PublishedMark)),
                "notifications": db.scalar(
                    select(func.count()).select_from(Notification)),
            }
        before = counts()
        assert before == {"homework": 6, "homework_statuses": 9,
                          "types": 3, "bands": 7, "assessments": 7,
                          "entries": 26, "publications": 5,
                          "published_marks": 20, "notifications": 0}
        seed_demo(db)
        seed_demo(db)
        assert counts() == before
    finally:
        db.close()

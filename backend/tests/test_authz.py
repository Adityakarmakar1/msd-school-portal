"""Authorisation matrix: object-level scope per role (contract rules)."""
import uuid

from app.models import School, Section, Student, User
from tests.conftest import section_id


def _children(client, guardian_headers):
    response = client.get("/v1/me/children", headers=guardian_headers)
    assert response.status_code == 200
    return response.json()["children"]


def test_guardian_own_children_ok_other_child_denied(client, guardian, guardian2):
    mine = _children(client, guardian)
    assert len(mine) == 2
    assert {c["section"] for c in mine} == {"A", "B"}  # VIII-A + V-B
    for child in mine:
        detail = client.get(f"/v1/children/{child['student_id']}", headers=guardian)
        assert detail.status_code == 200
        assert detail.json()["admission_no"] == child["admission_no"]

    other = _children(client, guardian2)
    assert len(other) == 1
    denied = client.get(f"/v1/children/{other[0]['student_id']}", headers=guardian)
    assert denied.status_code in (403, 404)


def test_guardian_inactive_link_denied(client, admin, guardian):
    child = _children(client, guardian)[0]
    links = client.get("/v1/admin/guardian-links", headers=admin,
                       params={"student_id": child["student_id"]}).json()
    link_id = links["guardian_links"][0]["id"]
    patched = client.patch(f"/v1/admin/guardian-links/{link_id}", headers=admin,
                           json={"status": "inactive"})
    assert patched.status_code == 200
    assert client.get(f"/v1/children/{child['student_id']}",
                      headers=guardian).status_code in (403, 404)
    remaining = _children(client, guardian)
    assert child["student_id"] not in {c["student_id"] for c in remaining}


def test_guardian_cannot_self_link(client, guardian, guardian2):
    other_child = _children(client, guardian2)[0]
    me = client.get("/v1/me", headers=guardian).json()
    response = client.post("/v1/admin/guardian-links", headers=guardian, json={
        "guardian_id": me["profile"]["guardian_id"],
        "student_id": other_child["student_id"], "relationship": "father"})
    assert response.status_code == 403


def test_student_self_ok_peer_denied(client, student, guardian2):
    me = client.get("/v1/me", headers=student).json()
    own_id = me["profile"]["student_id"]
    assert client.get(f"/v1/children/{own_id}", headers=student).status_code == 200
    peer_id = _children(client, guardian2)[0]["student_id"]
    assert client.get(f"/v1/children/{peer_id}",
                      headers=student).status_code in (403, 404)
    assert client.get("/v1/me/children", headers=student).status_code == 403


def test_teacher_assigned_roster_ok_unassigned_denied(client, admin, teacher):
    viiia = section_id(client, admin, "VIII", "A")
    viiib = section_id(client, admin, "VIII", "B")
    vb = section_id(client, admin, "V", "B")

    roster = client.get(f"/v1/classes/{viiia}/roster", headers=teacher)
    assert roster.status_code == 200
    assert len(roster.json()["students"]) == 4
    assert client.get(f"/v1/classes/{viiib}/roster",
                      headers=teacher).status_code in (403, 404)
    assert client.get(f"/v1/classes/{vb}/roster",
                      headers=teacher).status_code in (403, 404)

    assignments = client.get("/v1/me/assignments", headers=teacher).json()
    assert len(assignments["assignments"]) == 1
    assert assignments["assignments"][0]["subject"] == "Mathematics"
    assert assignments["assignments"][0]["is_class_teacher"] is True
    classes = client.get("/v1/teacher/classes", headers=teacher).json()["classes"]
    assert len(classes) == 1 and classes[0]["student_count"] == 4


def test_teacher_child_detail_scope(client, teacher, guardian, guardian2):
    assigned_child = next(c for c in _children(client, guardian)
                          if c["grade"] == "VIII")
    assert client.get(f"/v1/children/{assigned_child['student_id']}",
                      headers=teacher).status_code == 200
    unassigned_child = _children(client, guardian2)[0]  # VIII-B
    assert client.get(f"/v1/children/{unassigned_child['student_id']}",
                      headers=teacher).status_code in (403, 404)


def test_accounts_read_only_students_dashboard(client, accounts, guardian):
    assert client.get("/v1/admin/dashboard", headers=accounts).status_code == 200
    assert client.get("/v1/admin/students", headers=accounts).status_code == 200
    assert client.post("/v1/admin/grades", headers=accounts,
                       json={"name": "IX", "sort_order": 9}).status_code == 403
    assert client.post("/v1/admin/people", headers=accounts, json={
        "kind": "guardian", "display_name": "X",
        "identifier": "x@demo.msd"}).status_code == 403
    assert client.get("/v1/admin/audit", headers=accounts).status_code == 403
    assert client.get("/v1/admin/guardians", headers=accounts).status_code == 403
    assert client.get("/v1/admin/staff", headers=accounts).status_code == 403
    child_id = _children(client, guardian)[0]["student_id"]
    assert client.get(f"/v1/children/{child_id}", headers=accounts).status_code == 403


def test_principal_read_only_plus_audit(client, principal):
    assert client.get("/v1/admin/dashboard", headers=principal).status_code == 200
    assert client.get("/v1/admin/guardians", headers=principal).status_code == 200
    assert client.get("/v1/admin/audit", headers=principal).status_code == 200
    assert client.post("/v1/admin/grades", headers=principal,
                       json={"name": "IX", "sort_order": 9}).status_code == 403
    assert client.post("/v1/admin/people", headers=principal, json={
        "kind": "guardian", "display_name": "X",
        "identifier": "x@demo.msd"}).status_code == 403
    assert client.post("/v1/admin/timetable/publish",
                       headers=principal).status_code == 403


def test_tampered_random_uuid_denied(client, guardian, teacher, admin):
    random_id = str(uuid.uuid4())
    assert client.get(f"/v1/children/{random_id}",
                      headers=guardian).status_code in (403, 404)
    assert client.get(f"/v1/classes/{random_id}/roster",
                      headers=teacher).status_code in (403, 404)
    assert client.get(f"/v1/admin/students/{random_id}",
                      headers=admin).status_code == 404
    assert client.get("/v1/children/not-a-uuid",
                      headers=guardian).status_code in (403, 404)


def test_cross_school_ids_denied(client, admin):
    db = client.session_factory()
    other_school = School(name="Other School", code="OTHER")
    db.add(other_school)
    db.flush()
    other_user = User(school_id=other_school.id, identifier="kid@other.msd",
                      display_name="Other Kid", status="active")
    db.add(other_user)
    db.flush()
    other_student = Student(school_id=other_school.id, user_id=other_user.id,
                            admission_no="OTH1")
    db.add(other_student)
    db.commit()
    other_student_id = other_student.id
    db.close()
    assert client.get(f"/v1/children/{other_student_id}",
                      headers=admin).status_code in (403, 404)
    assert client.get(f"/v1/admin/students/{other_student_id}",
                      headers=admin).status_code == 404


def test_unauthenticated_denied(client):
    assert client.get("/v1/me").status_code == 401
    assert client.get("/v1/admin/dashboard").status_code == 401
    assert client.get("/v1/admin/students",
                      headers={"Authorization": "Bearer garbage"}).status_code == 401

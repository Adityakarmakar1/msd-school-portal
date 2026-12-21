"""Admin APIs: dashboard, people, academics, CSV import, timetable, audit."""
from tests.conftest import section_id

CSV_HEADER = ("admission_no,display_name,identifier,grade_name,section_name,"
              "guardian_identifier,relationship")


def test_dashboard_counts_from_seed(client, admin):
    dashboard = client.get("/v1/admin/dashboard", headers=admin).json()
    assert dashboard["students"] == 12
    assert dashboard["guardians"] == 2
    assert dashboard["staff"] == 5
    assert dashboard["sections"] == 3
    assert dashboard["subjects"] == 5
    assert dashboard["pending_invites"] == 0
    assert dashboard["timetable"] == {"status": "published", "version": 1}


def test_people_create_student_with_enrollment_and_duplicates(client, admin):
    viiib = section_id(client, admin, "VIII", "B")
    created = client.post("/v1/admin/people", headers=admin, json={
        "kind": "student", "display_name": "New Kid",
        "identifier": "newkid@demo.msd", "admission_no": "MSD2001",
        "section_id": viiib})
    assert created.status_code == 201
    person = created.json()["person"]
    assert person["account_status"] == "pending_activation"
    assert person["section"] == "B" and person["grade"] == "VIII"
    assert created.json()["activation_token"]

    dup_identifier = client.post("/v1/admin/people", headers=admin, json={
        "kind": "guardian", "display_name": "Copy",
        "identifier": "newkid@demo.msd"})
    assert dup_identifier.status_code == 409
    dup_admission = client.post("/v1/admin/people", headers=admin, json={
        "kind": "student", "display_name": "Copy Two",
        "identifier": "copy2@demo.msd", "admission_no": "MSD2001"})
    assert dup_admission.status_code == 409

    students = client.get("/v1/admin/students", headers=admin,
                          params={"search": "new kid"}).json()["students"]
    assert len(students) == 1 and students[0]["admission_no"] == "MSD2001"
    filtered = client.get("/v1/admin/students", headers=admin,
                          params={"section_id": viiib}).json()["students"]
    assert len(filtered) == 5


def test_guardian_link_crud_and_duplicate(client, admin, guardian):
    guardians = client.get("/v1/admin/guardians", headers=admin).json()["guardians"]
    guardian_profile = next(g for g in guardians
                            if g["identifier"] == "guardian2@demo.msd")
    assert guardian_profile["children_count"] == 1
    students = client.get("/v1/admin/students", headers=admin).json()["students"]
    target = next(s for s in students if s["admission_no"] == "MSD1002")

    created = client.post("/v1/admin/guardian-links", headers=admin, json={
        "guardian_id": guardian_profile["id"], "student_id": target["id"],
        "relationship": "mother", "can_pay": True, "can_pickup": False})
    assert created.status_code == 201
    duplicate = client.post("/v1/admin/guardian-links", headers=admin, json={
        "guardian_id": guardian_profile["id"], "student_id": target["id"],
        "relationship": "mother"})
    assert duplicate.status_code == 409
    patched = client.patch(f"/v1/admin/guardian-links/{created.json()['id']}",
                           headers=admin, json={"can_pickup": True})
    assert patched.json()["can_pickup"] is True


def test_academics_crud_and_teacher_assignment(client, admin, teacher):
    grade = client.post("/v1/admin/grades", headers=admin,
                        json={"name": "IX", "sort_order": 9})
    assert grade.status_code == 201
    assert client.post("/v1/admin/grades", headers=admin,
                       json={"name": "IX", "sort_order": 9}).status_code == 409
    section = client.post("/v1/admin/sections", headers=admin, json={
        "grade_id": grade.json()["id"], "name": "A", "capacity": 35})
    assert section.status_code == 201
    subject = client.post("/v1/admin/subjects", headers=admin,
                          json={"name": "Hindi", "code": "HIN"})
    assert subject.status_code == 201
    patched = client.patch(f"/v1/admin/subjects/{subject.json()['id']}",
                           headers=admin, json={"code": "HINDI"})
    assert patched.json()["code"] == "HINDI"
    year = client.post("/v1/admin/academic-years", headers=admin, json={
        "name": "2027-28", "starts_on": "2027-04-01", "ends_on": "2028-03-31"})
    assert year.status_code == 201
    term = client.post("/v1/admin/terms", headers=admin, json={
        "academic_year_id": year.json()["id"], "name": "Term 1"})
    assert term.status_code == 201

    # Assigning teacher to VIII-B grants roster access; deleting revokes it.
    viiib = section_id(client, admin, "VIII", "B")
    staff = client.get("/v1/admin/staff", headers=admin).json()["staff"]
    teacher_user = next(s for s in staff if s["identifier"] == "teacher@demo.msd")
    subjects = client.get("/v1/admin/subjects", headers=admin).json()["items"]
    maths = next(s for s in subjects if s["name"] == "Mathematics")
    assignment = client.post("/v1/admin/teacher-assignments", headers=admin, json={
        "teacher_user_id": teacher_user["user_id"], "section_id": viiib,
        "subject_id": maths["id"], "is_class_teacher": False})
    assert assignment.status_code == 201
    assert client.get(f"/v1/classes/{viiib}/roster",
                      headers=teacher).status_code == 200
    assert client.delete(
        f"/v1/admin/teacher-assignments/{assignment.json()['id']}",
        headers=admin).status_code == 204
    assert client.get(f"/v1/classes/{viiib}/roster",
                      headers=teacher).status_code in (403, 404)


def _import_csv():
    return "\n".join([
        CSV_HEADER,
        # ok, with existing guardian link
        "MSD3001,Imported One,imp1@demo.msd,VIII,B,guardian@demo.msd,father",
        # ok, no guardian
        "MSD3002,Imported Two,imp2@demo.msd,V,B,,",
        # duplicate admission already in DB (seed MSD1001)
        "MSD1001,Dup Admission,dup1@demo.msd,VIII,A,,",
        # duplicate identifier within the file
        "MSD3003,Dup Identifier,imp1@demo.msd,V,B,,",
        # error: unknown section
        "MSD3004,Bad Section,bad1@demo.msd,VIII,Z,,",
        # error: guardian does not exist
        "MSD3005,Bad Guardian,bad2@demo.msd,V,B,ghost@demo.msd,father",
        # error: missing required field
        "MSD3006,,bad3@demo.msd,V,B,,",
    ])


def test_csv_dry_run_no_writes(client, admin):
    before = client.get("/v1/admin/dashboard", headers=admin).json()["students"]
    response = client.post("/v1/admin/imports/students/dry-run", headers=admin,
                           json={"csv_text": _import_csv()})
    assert response.status_code == 200
    body = response.json()
    assert body["summary"] == {"total": 7, "ok": 2, "duplicates": 2, "errors": 3}
    statuses = [row["status"] for row in body["rows"]]
    assert statuses == ["ok", "ok", "duplicate", "duplicate",
                        "error", "error", "error"]
    after = client.get("/v1/admin/dashboard", headers=admin).json()["students"]
    assert after == before


def test_csv_commit_creates_and_recommit_idempotent(client, admin, guardian):
    children_before = len(client.get("/v1/me/children",
                                     headers=guardian).json()["children"])
    committed = client.post("/v1/admin/imports/students/commit", headers=admin,
                            json={"csv_text": _import_csv()})
    assert committed.status_code == 200
    body = committed.json()
    assert body["created"] == 2 and body["skipped"] == 5
    dashboard = client.get("/v1/admin/dashboard", headers=admin).json()
    assert dashboard["students"] == 14
    assert dashboard["pending_invites"] == 2
    # Guardian link from the CSV was created.
    children_after = len(client.get("/v1/me/children",
                                    headers=guardian).json()["children"])
    assert children_after == children_before + 1

    recommitted = client.post("/v1/admin/imports/students/commit", headers=admin,
                              json={"csv_text": _import_csv()})
    assert recommitted.json()["created"] == 0
    assert client.get("/v1/admin/dashboard",
                      headers=admin).json()["students"] == 14


def test_timetable_conflicts_and_publish(client, admin):
    timetable = client.get("/v1/admin/timetable", headers=admin).json()
    assert timetable["version"] == {"id": timetable["version"]["id"],
                                    "number": 1, "status": "published"}
    assert len(timetable["periods"]) == 10

    staff = client.get("/v1/admin/staff", headers=admin).json()["staff"]
    teacher_user = next(s for s in staff if s["identifier"] == "teacher@demo.msd")
    subjects = client.get("/v1/admin/subjects", headers=admin).json()["items"]
    maths = next(s for s in subjects if s["name"] == "Mathematics")
    viiia = section_id(client, admin, "VIII", "A")
    viiib = section_id(client, admin, "VIII", "B")

    # A third teacher (pending account is fine for timetable references).
    third = client.post("/v1/admin/people", headers=admin, json={
        "kind": "staff", "display_name": "Third Teacher",
        "identifier": "teacher3@demo.msd", "roles": ["teacher"]})
    third_id = third.json()["person"]["user_id"]

    def add_period(section, teacher_id, room, day=1, period_no=1,
                   start="08:00", end="08:45"):
        return client.post("/v1/admin/timetable/periods", headers=admin, json={
            "section_id": section, "subject_id": maths["id"],
            "teacher_user_id": teacher_id, "day_of_week": day,
            "period_no": period_no, "start_time": start, "end_time": end,
            "room": room})

    # Teacher conflict: teacher already teaches VIII-A Mon period 1.
    assert add_period(viiib, teacher_user["user_id"], "R-999").status_code == 409
    # Room conflict: R-201 hosts VIII-A Mon period 1.
    assert add_period(viiib, third_id, "R-201").status_code == 409
    # Section conflict: VIII-A already has Mon period 1.
    assert add_period(viiia, third_id, "R-999").status_code == 409
    # A free slot works (creates draft v2 copied from published v1).
    created = add_period(viiib, third_id, "R-202", day=5, period_no=1)
    assert created.status_code == 201
    draft = client.get("/v1/admin/timetable", headers=admin).json()
    assert draft["version"]["number"] == 2
    assert draft["version"]["status"] == "draft"
    assert len(draft["periods"]) == 11

    published = client.post("/v1/admin/timetable/publish", headers=admin)
    assert published.status_code == 200
    assert published.json()["version"]["status"] == "published"
    assert published.json()["version"]["number"] == 2
    dashboard = client.get("/v1/admin/dashboard", headers=admin).json()
    assert dashboard["timetable"] == {"status": "published", "version": 2}
    # Re-publish is idempotent.
    again = client.post("/v1/admin/timetable/publish", headers=admin)
    assert again.json()["version"]["number"] == 2


def test_audit_records_privileged_actions(client, admin, principal):
    client.post("/v1/admin/people", headers=admin, json={
        "kind": "guardian", "display_name": "Audited",
        "identifier": "audited@demo.msd"})
    events = client.get("/v1/admin/audit", headers=principal,
                        params={"limit": 20}).json()["events"]
    actions = [e["action"] for e in events]
    assert "people.create" in actions
    event = next(e for e in events if e["action"] == "people.create")
    assert event["actor"] == "admin@demo.msd"
    assert event["target_type"] == "guardian"

"""M5 finance tests: fee structures, invoices, manual payments ledger,
receipts, concessions, waive/cancel, disabled online adapter, signed
webhook scaffold, authz matrix, dashboards, seed idempotency.

All amounts integer paise. The webhook secret below is a synthetic test
value set only in-process via monkeypatch - no real gateway exists.
"""
import hashlib
import hmac
import json

from sqlalchemy import func, select

from app.core.config import settings
from app.models import FeeInvoice, FeePayment, FeeReceipt, Student, User
from app.seed import seed_demo
from tests.conftest import headers

TEST_WEBHOOK_SECRET = "synthetic-test-webhook-secret-not-real"


def invoices_by_admission(client, hdrs):
    rows = client.get("/v1/finance/invoices", headers=hdrs).json()["invoices"]
    return {row["admission_no"]: row for row in rows}


def student_id_by_admission(client, admin, admission_no):
    students = client.get("/v1/admin/students", headers=admin).json()["students"]
    return next(s["id"] for s in students
                if s["admission_no"] == admission_no)


def sign(body: bytes, secret=TEST_WEBHOOK_SECRET):
    digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return {"X-Payment-Signature": f"sha256={digest}",
            "Content-Type": "application/json"}


def test_seeded_finance_states_and_dashboards(client, admin, accounts,
                                              principal, teacher, guardian,
                                              guardian2, student):
    by_adm = invoices_by_admission(client, accounts)
    assert len(by_adm) == 12
    # Partial / paid / concession / unpaid mix, all integer paise.
    assert by_adm["MSD1001"]["status"] == "partially_paid"
    assert by_adm["MSD1001"]["balance_paise"] == 1_600_000
    assert by_adm["MSD1002"]["status"] == "paid"
    assert by_adm["MSD1002"]["balance_paise"] == 0
    assert by_adm["MSD1003"]["concession_paise"] == 200_000
    assert by_adm["MSD1003"]["total_paise"] == 2_400_000
    assert by_adm["MSD1009"]["status"] == "partially_paid"
    assert by_adm["MSD1009"]["balance_paise"] == 1_650_000
    assert all(inv["is_demo"] for inv in by_adm.values())
    assert all(inv["currency"] == "INR" for inv in by_adm.values())
    # Overdue derived from due date + balance; demo late fee assessed
    # only past grace (MSD1005 due 10d ago, grace 7) not within it.
    assert by_adm["MSD1005"]["is_overdue"] is True
    assert by_adm["MSD1005"]["late_fee_paise"] == 50_000
    assert by_adm["MSD1005"]["total_paise"] == 2_650_000
    assert by_adm["MSD1006"]["is_overdue"] is True
    assert by_adm["MSD1006"]["late_fee_paise"] == 0
    assert by_adm["MSD1001"]["is_overdue"] is False
    # Line snapshot sums to subtotal - concession.
    detail = client.get(f"/v1/finance/invoices/{by_adm['MSD1003']['id']}",
                        headers=accounts).json()
    assert sum(line["amount_paise"] for line in detail["lines"]) == 2_400_000
    assert {line["kind"] for line in detail["lines"]} == {"fee", "concession"}

    summary = client.get("/v1/finance/summary", headers=accounts).json()
    assert summary["collections_today_paise"] == 1_000_000
    assert summary["collections_today_count"] == 1
    assert summary["outstanding_total_paise"] == 23_000_000
    assert summary["overdue_count"] == 2
    assert summary["online_payment"]["enabled"] is False

    student_dash = client.get("/v1/dashboard", headers=student).json()
    assert student_dash["fees"]["outstanding_paise"] == 1_600_000
    assert student_dash["student"]["fees"]["overdue_count"] == 0
    assert "homework" in student_dash  # M4 keys unchanged
    guardian_dash = client.get("/v1/dashboard", headers=guardian).json()
    children = {c["admission_no"]: c for c in guardian_dash["children"]}
    assert children["MSD1001"]["fees"]["outstanding_paise"] == 1_600_000
    assert children["MSD1009"]["fees"]["outstanding_paise"] == 1_650_000
    assert children["MSD1001"]["can_pay"] is True
    accounts_dash = client.get("/v1/dashboard", headers=accounts).json()
    assert accounts_dash["fees"]["collections_today_paise"] == 1_000_000
    assert accounts_dash["students"] == 12
    principal_dash = client.get("/v1/dashboard", headers=principal).json()
    assert principal_dash["read_only"] is True
    assert principal_dash["fees"]["outstanding_total_paise"] == 23_000_000
    teacher_dash = client.get("/v1/dashboard", headers=teacher).json()
    assert "fees" not in teacher_dash


def test_fee_head_and_structure_crud_versioning(client, admin, accounts,
                                                principal):
    head = client.post("/v1/finance/fee-heads", headers=accounts, json={
        "name": "Library Fee", "code": "LIBRARY"})
    assert head.status_code == 201, head.text
    assert head.json()["is_demo"] is False
    dup = client.post("/v1/finance/fee-heads", headers=accounts, json={
        "name": "Again", "code": "LIBRARY"})
    assert dup.status_code == 409
    assert client.post("/v1/finance/fee-heads", headers=principal, json={
        "name": "Nope", "code": "NOPE"}).status_code == 403

    structures = client.get("/v1/finance/fee-structures",
                            headers=principal).json()["fee_structures"]
    viii = next(s for s in structures if s["grade"] == "VIII")
    assert viii["version"] == 1 and viii["total_paise"] == 2_600_000
    assert viii["late_fee_enabled"] is True and viii["is_demo"] is True
    grade_v = next(s for s in structures if s["grade"] == "V")
    assert grade_v["late_fee_enabled"] is False  # default off

    # Editing amounts of a structure that already issued invoices: 409.
    tuition = next(i for i in viii["items"]
                   if i["fee_head_code"] == "TUITION")
    patch = client.patch(f"/v1/finance/fee-structures/{viii['id']}",
                         headers=accounts, json={"items": [
                             {"fee_head_id": tuition["fee_head_id"],
                              "amount_paise": 1}]})
    assert patch.status_code == 409
    # A new version supersedes v1; issued invoices keep their snapshot.
    new = client.post("/v1/finance/fee-structures", headers=admin, json={
        "grade_id": viii["grade_id"], "term_id": viii["term_id"],
        "name": "Grade VIII Term 2 revised", "due_date": "2027-01-20",
        "items": [{"fee_head_id": tuition["fee_head_id"],
                   "amount_paise": 1_900_000},
                  {"fee_head_id": head.json()["id"],
                   "amount_paise": 50_000}]})
    assert new.status_code == 201, new.text
    assert new.json()["version"] == 2
    assert new.json()["late_fee_enabled"] is False
    old = client.get(f"/v1/finance/fee-structures/{viii['id']}",
                     headers=accounts).json()
    assert old["status"] == "superseded"
    by_adm = invoices_by_admission(client, accounts)
    assert by_adm["MSD1004"]["total_paise"] == 2_600_000
    assert by_adm["MSD1004"]["structure_version"] == 1
    # Late fee enabled without amount is rejected; unknown head 404;
    # duplicate head in items 422.
    bad = client.post("/v1/finance/fee-structures", headers=accounts, json={
        "grade_id": viii["grade_id"], "term_id": viii["term_id"],
        "due_date": "2027-01-20", "late_fee_enabled": True,
        "items": [{"fee_head_id": tuition["fee_head_id"],
                   "amount_paise": 100}]})
    assert bad.status_code == 422
    audit = client.get("/v1/admin/audit", headers=admin).json()["events"]
    actions = {e["action"] for e in audit}
    assert {"fee_head.create", "fee_structure.create"} <= actions


def test_invoice_generation_idempotency(client, accounts):
    structures = client.get("/v1/finance/fee-structures",
                            headers=accounts).json()["fee_structures"]
    viii = next(s for s in structures if s["grade"] == "VIII")
    again = client.post("/v1/finance/invoices/generate", headers=accounts,
                        json={"term_id": viii["term_id"],
                              "grade_id": viii["grade_id"]})
    assert again.status_code == 200, again.text
    body = again.json()
    assert body["created_count"] == 0 and body["existing_count"] == 8
    assert len(invoices_by_admission(client, accounts)) == 12

    # New structure version: open invoice blocks double-billing unless
    # explicitly allowed; then regeneration of that version is a no-op.
    tuition = next(i for i in viii["items"]
                   if i["fee_head_code"] == "TUITION")
    v2 = client.post("/v1/finance/fee-structures", headers=accounts, json={
        "grade_id": viii["grade_id"], "term_id": viii["term_id"],
        "due_date": "2027-02-01",
        "items": [{"fee_head_id": tuition["fee_head_id"],
                   "amount_paise": 100_000}]}).json()
    student4 = invoices_by_admission(client, accounts)["MSD1004"]
    blocked = client.post("/v1/finance/invoices/generate", headers=accounts,
                          json={"term_id": viii["term_id"],
                                "student_id": student4["student_id"]})
    assert blocked.json()["created_count"] == 0
    assert blocked.json()["skipped"] == [
        {"student_id": student4["student_id"],
         "reason": "open_invoice_exists"}]
    allowed = client.post("/v1/finance/invoices/generate", headers=accounts,
                          json={"term_id": viii["term_id"],
                                "student_id": student4["student_id"],
                                "allow_additional": True})
    assert allowed.status_code == 201
    assert allowed.json()["invoices"][0]["fee_structure_id"] == v2["id"]
    assert allowed.json()["invoices"][0]["total_paise"] == 100_000
    regen = client.post("/v1/finance/invoices/generate", headers=accounts,
                        json={"term_id": viii["term_id"],
                              "student_id": student4["student_id"],
                              "fee_structure_id": v2["id"],
                              "allow_additional": True})
    assert regen.json()["created_count"] == 0
    assert regen.json()["existing_count"] == 1
    # Grade mismatch for a single student is a clear 422.
    grade_v_student = invoices_by_admission(client, accounts)["MSD1011"]
    mismatch = client.post("/v1/finance/invoices/generate", headers=accounts,
                           json={"term_id": viii["term_id"],
                                 "student_id": grade_v_student["student_id"],
                                 "fee_structure_id": v2["id"]})
    assert mismatch.status_code == 422


def test_manual_payment_partial_overpay_idempotency_receipt(
        client, accounts, guardian, guardian2, student):
    invoice = invoices_by_admission(client, accounts)["MSD1001"]
    payload = {"invoice_id": invoice["id"], "amount_paise": 600_000,
               "mode": "cash", "reference": "RCPT-BOOK-9",
               "idempotency_key": "test-pay-1"}
    created = client.post("/v1/finance/payments", headers=accounts,
                          json=payload)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["status"] == "recorded" and body["channel"] == "manual"
    assert body["receipt_number"] == "RCPT-2026-27-0005"  # after 4 seeded
    assert body["invoice"]["balance_paise"] == 1_000_000
    assert body["invoice"]["status"] == "partially_paid"
    # Replay: same key + same payload returns the original, no duplicate.
    replay = client.post("/v1/finance/payments", headers=accounts,
                         json=payload)
    assert replay.status_code == 200
    assert replay.json()["id"] == body["id"]
    assert replay.json()["idempotent_replay"] is True
    # Same key, different amount: conflict.
    conflicted = client.post("/v1/finance/payments", headers=accounts, json={
        **payload, "amount_paise": 1})
    assert conflicted.status_code == 409
    # Overpay guard, float paise, zero and future paid_on all rejected.
    over = client.post("/v1/finance/payments", headers=accounts, json={
        "invoice_id": invoice["id"], "amount_paise": 1_000_001,
        "mode": "cash", "idempotency_key": "test-pay-over"})
    assert over.status_code == 422
    for bad_amount in (100.5, 0, -5):
        bad = client.post("/v1/finance/payments", headers=accounts, json={
            "invoice_id": invoice["id"], "amount_paise": bad_amount,
            "mode": "cash", "idempotency_key": f"bad-{bad_amount}"})
        assert bad.status_code == 422, bad_amount
    # Receipt readable by linked guardian + the student; not other family.
    receipt = client.get(f"/v1/receipts/{body['receipt_id']}",
                         headers=guardian)
    assert receipt.status_code == 200
    assert receipt.json()["amount_paise"] == 600_000
    assert receipt.json()["can_pay"] is True
    own = client.get(f"/v1/receipts/{body['receipt_id']}", headers=student)
    assert own.status_code == 200 and own.json()["read_only"] is True
    assert client.get(f"/v1/receipts/{body['receipt_id']}",
                      headers=guardian2).status_code == 404
    # Paying the exact remaining balance settles the invoice.
    settle = client.post("/v1/finance/payments", headers=accounts, json={
        "invoice_id": invoice["id"], "amount_paise": 1_000_000,
        "mode": "upi_office", "reference": "UPI-REF-1",
        "idempotency_key": "test-pay-2"})
    assert settle.json()["invoice"]["status"] == "paid"
    assert settle.json()["receipt_number"] == "RCPT-2026-27-0006"
    extra = client.post("/v1/finance/payments", headers=accounts, json={
        "invoice_id": invoice["id"], "amount_paise": 1, "mode": "cash",
        "idempotency_key": "test-pay-3"})
    assert extra.status_code == 422  # balance is 0


def test_payment_reversal_restores_balance(client, admin, accounts,
                                           principal, guardian):
    invoice = invoices_by_admission(client, accounts)["MSD1009"]
    payment = client.post("/v1/finance/payments", headers=accounts, json={
        "invoice_id": invoice["id"], "amount_paise": 650_000,
        "mode": "cheque", "reference": "CHQ-77",
        "idempotency_key": "rev-1"}).json()
    assert payment["invoice"]["balance_paise"] == 1_000_000
    assert client.post(f"/v1/finance/payments/{payment['id']}/reverse",
                       headers=principal,
                       json={"reason": "x"}).status_code == 403
    assert client.post(f"/v1/finance/payments/{payment['id']}/reverse",
                       headers=guardian,
                       json={"reason": "x"}).status_code == 403
    reversed_body = client.post(
        f"/v1/finance/payments/{payment['id']}/reverse", headers=accounts,
        json={"reason": "Cheque bounced (demo)."})
    assert reversed_body.status_code == 200, reversed_body.text
    assert reversed_body.json()["status"] == "reversed"
    assert reversed_body.json()["invoice"]["balance_paise"] == 1_650_000
    assert reversed_body.json()["invoice"]["status"] == "partially_paid"
    # Receipt is retained but visibly void; reversal is idempotent.
    receipt = client.get(f"/v1/receipts/{payment['receipt_id']}",
                         headers=guardian).json()
    assert receipt["is_void"] is True
    assert receipt["payment_status"] == "reversed"
    again = client.post(f"/v1/finance/payments/{payment['id']}/reverse",
                        headers=accounts, json={"reason": "again"})
    assert again.json()["idempotent_replay"] is True
    audit = client.get("/v1/admin/audit", headers=admin).json()["events"]
    assert any(e["action"] == "fee_payment.reverse" for e in audit)


def test_concessions_percentage_cap_and_revoke(client, admin, accounts,
                                               principal):
    invoice = invoices_by_admission(client, accounts)["MSD1004"]
    # 12.5% of subtotal 2,600,000 = 325,000 paise, applied immediately.
    concession = client.post("/v1/finance/concessions", headers=accounts,
                             json={"student_id": invoice["student_id"],
                                   "term_id": invoice["term_id"],
                                   "concession_type": "percentage",
                                   "percent_bps": 1250,
                                   "reason": "Demo merit concession."})
    assert concession.status_code == 201, concession.text
    assert concession.json()["status"] == "applied"
    assert concession.json()["applied_amount_paise"] == 325_000
    updated = client.get(f"/v1/finance/invoices/{invoice['id']}",
                         headers=accounts).json()
    assert updated["balance_paise"] == 2_600_000 - 325_000
    # Reason is mandatory; principal cannot grant concessions.
    assert client.post("/v1/finance/concessions", headers=accounts, json={
        "student_id": invoice["student_id"], "amount_paise": 100,
        "reason": ""}).status_code == 422
    assert client.post("/v1/finance/concessions", headers=principal, json={
        "student_id": invoice["student_id"], "amount_paise": 100,
        "reason": "no"}).status_code == 403
    # Revoke restores the balance and keeps a reversing line.
    revoked = client.post(
        f"/v1/finance/concessions/{concession.json()['id']}/revoke",
        headers=admin, json={"reason": "Granted in error (demo)."})
    assert revoked.json()["status"] == "revoked"
    restored = client.get(f"/v1/finance/invoices/{invoice['id']}",
                          headers=accounts).json()
    assert restored["balance_paise"] == 2_600_000
    assert sum(line["amount_paise"] for line in restored["lines"]) == \
        2_600_000
    # A fixed concession larger than the balance caps at the balance.
    capped = client.post("/v1/finance/concessions", headers=accounts, json={
        "student_id": invoice["student_id"], "term_id": invoice["term_id"],
        "amount_paise": 99_000_000, "reason": "Full waiver via concession."})
    assert capped.json()["applied_amount_paise"] == 2_600_000
    settled = client.get(f"/v1/finance/invoices/{invoice['id']}",
                         headers=accounts).json()
    assert settled["balance_paise"] == 0 and settled["status"] == "paid"
    audit = client.get("/v1/admin/audit", headers=admin).json()["events"]
    actions = {e["action"] for e in audit}
    assert {"fee_concession.create", "fee_concession.revoke"} <= actions


def test_waive_and_cancel(client, accounts, principal):
    by_adm = invoices_by_admission(client, accounts)
    waived = client.post(
        f"/v1/finance/invoices/{by_adm['MSD1007']['id']}/waive",
        headers=accounts, json={"reason": "Hardship waiver (demo)."})
    assert waived.status_code == 200, waived.text
    assert waived.json()["status"] == "waived"
    assert waived.json()["waived_paise"] == 2_600_000
    assert waived.json()["balance_paise"] == 0
    pay_waived = client.post("/v1/finance/payments", headers=accounts, json={
        "invoice_id": by_adm["MSD1007"]["id"], "amount_paise": 1,
        "mode": "cash", "idempotency_key": "waived-pay"})
    assert pay_waived.status_code == 409
    cancelled = client.post(
        f"/v1/finance/invoices/{by_adm['MSD1008']['id']}/cancel",
        headers=accounts, json={"reason": "Duplicate billing (demo)."})
    assert cancelled.json()["status"] == "cancelled"
    # Paid invoice can be neither waived nor cancelled; partial cannot
    # cancel until payments are reversed. Principal writes are 403.
    assert client.post(
        f"/v1/finance/invoices/{by_adm['MSD1002']['id']}/waive",
        headers=accounts, json={"reason": "x"}).status_code == 409
    assert client.post(
        f"/v1/finance/invoices/{by_adm['MSD1001']['id']}/cancel",
        headers=accounts, json={"reason": "x"}).status_code == 409
    assert client.post(
        f"/v1/finance/invoices/{by_adm['MSD1004']['id']}/waive",
        headers=principal, json={"reason": "x"}).status_code == 403


def test_authz_matrix(client, admin, accounts, principal, teacher, guardian,
                      guardian2, student):
    by_adm = invoices_by_admission(client, accounts)
    invoice = by_adm["MSD1001"]
    other_child_invoice = by_adm["MSD1005"]
    payment_id = invoice["payments"][0]["id"]
    receipt_id = invoice["payments"][0]["receipt_id"]
    # Teacher: no fee access anywhere.
    for method, path in [
            ("GET", "/v1/finance/fee-heads"),
            ("GET", "/v1/finance/fee-structures"),
            ("GET", "/v1/finance/invoices"),
            ("GET", f"/v1/finance/invoices/{invoice['id']}"),
            ("GET", "/v1/finance/payments"),
            ("GET", f"/v1/finance/payments/{payment_id}"),
            ("GET", f"/v1/receipts/{receipt_id}"),
            ("GET", f"/v1/fees/students/{invoice['student_id']}"),
            ("GET", "/v1/finance/summary"),
            ("GET", "/v1/finance/online-payment/status")]:
        response = client.request(method, path, headers=teacher)
        assert response.status_code == 403, (method, path)
    assert client.post("/v1/finance/online-payments/initiate",
                       headers=teacher,
                       json={"invoice_id": invoice["id"]}).status_code == 403
    # Guardian: linked children only, cross-child is 404 (no leak).
    assert client.get(f"/v1/finance/invoices/{invoice['id']}",
                      headers=guardian).status_code == 200
    assert client.get(f"/v1/finance/invoices/{other_child_invoice['id']}",
                      headers=guardian).status_code == 404
    assert client.get(f"/v1/fees/students/{other_child_invoice['student_id']}",
                      headers=guardian).status_code == 404
    assert client.get(f"/v1/finance/invoices/{invoice['id']}",
                      headers=guardian2).status_code == 404
    mine = client.get("/v1/finance/invoices", headers=guardian).json()
    assert {i["admission_no"] for i in mine["invoices"]} == {
        "MSD1001", "MSD1009"}
    assert all(i["can_pay"] is True for i in mine["invoices"])
    # Student: own read-only only.
    fees = client.get("/v1/fees/me", headers=student).json()
    assert fees["read_only"] is True and fees["can_pay"] is False
    assert fees["summary"]["outstanding_paise"] == 1_600_000
    peer = by_adm["MSD1002"]
    assert client.get(f"/v1/fees/students/{peer['student_id']}",
                      headers=student).status_code == 404
    assert client.post("/v1/finance/payments", headers=student, json={
        "invoice_id": invoice["id"], "amount_paise": 1, "mode": "cash",
        "idempotency_key": "student-pay"}).status_code == 403
    assert client.post("/v1/finance/online-payments/initiate",
                       headers=student,
                       json={"invoice_id": invoice["id"]}).status_code == 403
    # Principal reads finance, writes denied; accounts operates finance
    # but still has no academic access (M4 rule unchanged).
    assert client.get("/v1/finance/invoices",
                      headers=principal).status_code == 200
    assert client.post("/v1/finance/payments", headers=principal, json={
        "invoice_id": invoice["id"], "amount_paise": 1, "mode": "cash",
        "idempotency_key": "principal-pay"}).status_code == 403
    assert client.get("/v1/homework", headers=accounts).status_code == 403


def test_guardian_without_can_pay(client, admin, guardian, accounts):
    links = client.get("/v1/admin/guardian-links",
                       headers=admin).json()["items"]
    invoice = invoices_by_admission(client, accounts)["MSD1001"]
    link = next(item for item in links
                if item["student_id"] == invoice["student_id"]
                and item["can_pay"])
    patched = client.patch(f"/v1/admin/guardian-links/{link['id']}",
                           headers=admin, json={"can_pay": False})
    assert patched.status_code == 200, patched.text
    fees = client.get(f"/v1/fees/students/{invoice['student_id']}",
                      headers=guardian).json()
    assert fees["can_pay"] is False and fees["read_only"] is True
    assert fees["invoices"][0]["can_pay"] is False
    initiate = client.post("/v1/finance/online-payments/initiate",
                           headers=guardian,
                           json={"invoice_id": invoice["id"]})
    assert initiate.status_code == 403


def test_online_initiation_disabled_adapter(client, accounts, guardian):
    invoice = invoices_by_admission(client, accounts)["MSD1001"]
    before = client.get("/v1/finance/payments",
                        headers=accounts).json()["payments"]
    response = client.post("/v1/finance/online-payments/initiate",
                           headers=guardian,
                           json={"invoice_id": invoice["id"]})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["enabled"] is False and body["status"] == "disabled"
    assert "school to choose provider" in body["label"]
    assert body["checkout_url"] is None
    assert body["payment_order_id"] is None
    assert body["balance_paise"] == 1_600_000
    after = client.get("/v1/finance/payments",
                       headers=accounts).json()["payments"]
    assert len(after) == len(before)  # no fake order/payment created
    status = client.get("/v1/finance/online-payment/status",
                        headers=guardian).json()
    assert status["enabled"] is False


def test_webhook_disabled_and_bad_signature(client, accounts, monkeypatch):
    monkeypatch.setattr(settings, "payment_webhook_secret", "")
    body = json.dumps({"event_id": "evt-x", "type": "payment.captured",
                       "data": {"status": "captured"}}).encode()
    disabled = client.post("/v1/payments/webhook", content=body,
                           headers=sign(body))
    assert disabled.status_code == 503
    assert disabled.json()["error"]["code"] == "payment_webhook_disabled"
    monkeypatch.setattr(settings, "payment_webhook_secret",
                        TEST_WEBHOOK_SECRET)
    bad = client.post("/v1/payments/webhook", content=body, headers={
        "X-Payment-Signature": "sha256=deadbeef",
        "Content-Type": "application/json"})
    assert bad.status_code == 401
    unsigned = client.post("/v1/payments/webhook", content=body, headers={
        "Content-Type": "application/json"})
    assert unsigned.status_code == 401


def test_webhook_settles_once_with_dedupe(client, accounts, guardian,
                                          monkeypatch):
    monkeypatch.setattr(settings, "payment_webhook_secret",
                        TEST_WEBHOOK_SECRET)
    invoice = invoices_by_admission(client, accounts)["MSD1009"]
    payload = {"event_id": "evt-demo-1", "type": "payment.captured",
               "data": {"status": "captured", "invoice_id": invoice["id"],
                        "amount_paise": 650_000,
                        "provider_transaction_id": "txn-demo-1",
                        "provider": "synthetic-test-provider"}}
    body = json.dumps(payload).encode()
    settled = client.post("/v1/payments/webhook", content=body,
                          headers=sign(body))
    assert settled.status_code == 200, settled.text
    result = settled.json()
    assert result["status"] == "processed"
    assert result["receipt_number"] == "RCPT-2026-27-0005"
    assert result["balance_paise"] == 1_000_000
    # Duplicate delivery of the same event: one allocation, one receipt.
    duplicate = client.post("/v1/payments/webhook", content=body,
                            headers=sign(body))
    assert duplicate.json()["status"] == "duplicate"
    # Same provider transaction under a new event id also dedupes.
    payload2 = {**payload, "event_id": "evt-demo-2"}
    body2 = json.dumps(payload2).encode()
    dup_txn = client.post("/v1/payments/webhook", content=body2,
                          headers=sign(body2))
    assert dup_txn.json()["status"] == "duplicate"
    updated = client.get(f"/v1/finance/invoices/{invoice['id']}",
                         headers=guardian).json()
    assert updated["paid_paise"] == 1_150_000
    online = [p for p in updated["payments"] if p["channel"] == "online"]
    assert len(online) == 1 and online[0]["status"] == "recorded"
    receipt = client.get(f"/v1/receipts/{result['receipt_id']}",
                         headers=guardian)
    assert receipt.status_code == 200


def test_webhook_pending_order_failed_and_overpay(client, accounts,
                                                  monkeypatch):
    monkeypatch.setattr(settings, "payment_webhook_secret",
                        TEST_WEBHOOK_SECRET)
    invoice = invoices_by_admission(client, accounts)["MSD1004"]
    # A pending online order (as a future enabled gateway would create;
    # inserted directly here because initiation is disabled).
    db = client.session_factory()
    student = db.scalar(select(Student).where(
        Student.id == invoice["student_id"]))
    pending = FeePayment(
        school_id=student.school_id, invoice_id=invoice["id"],
        student_id=student.id, amount_paise=400_000, channel="online",
        mode="online", idempotency_key="test-pending-order-1",
        status="pending", provider="synthetic-test-provider",
        provider_order_id="order-demo-1")
    db.add(pending)
    db.commit()
    pending_id = pending.id
    db.close()
    # Amount mismatch against the order is rejected, nothing settles.
    mismatch = {"event_id": "evt-mismatch", "type": "payment.captured",
                "data": {"status": "captured",
                         "payment_order_id": pending_id,
                         "amount_paise": 399_999}}
    body = json.dumps(mismatch).encode()
    assert client.post("/v1/payments/webhook", content=body,
                       headers=sign(body)).status_code == 422
    settle = {"event_id": "evt-settle", "type": "payment.captured",
              "data": {"status": "captured",
                       "payment_order_id": pending_id,
                       "amount_paise": 400_000,
                       "provider_transaction_id": "txn-order-1"}}
    body = json.dumps(settle).encode()
    response = client.post("/v1/payments/webhook", content=body,
                           headers=sign(body))
    assert response.status_code == 200, response.text
    assert response.json()["payment_id"] == pending_id
    assert response.json()["balance_paise"] == 2_200_000
    # Overpay via webhook is rejected and recorded; replay dedupes.
    over = {"event_id": "evt-over", "type": "payment.captured",
            "data": {"status": "captured", "invoice_id": invoice["id"],
                     "amount_paise": 2_200_001,
                     "provider_transaction_id": "txn-over"}}
    body = json.dumps(over).encode()
    assert client.post("/v1/payments/webhook", content=body,
                       headers=sign(body)).status_code == 422
    replay = client.post("/v1/payments/webhook", content=body,
                         headers=sign(body))
    assert replay.json()["status"] == "duplicate"
    assert replay.json()["original_status"] == "rejected"
    # Failed outcome marks a pending order failed, no receipt.
    db = client.session_factory()
    pending2 = FeePayment(
        school_id=student.school_id, invoice_id=invoice["id"],
        student_id=student.id, amount_paise=100_000, channel="online",
        mode="online", idempotency_key="test-pending-order-2",
        status="pending", provider_order_id="order-demo-2")
    db.add(pending2)
    db.commit()
    pending2_id = pending2.id
    db.close()
    failed = {"event_id": "evt-failed", "type": "payment.failed",
              "data": {"status": "failed",
                       "payment_order_id": pending2_id}}
    body = json.dumps(failed).encode()
    response = client.post("/v1/payments/webhook", content=body,
                           headers=sign(body))
    assert response.json()["payment_status"] == "failed"
    payment = client.get(f"/v1/finance/payments/{pending2_id}",
                         headers=accounts).json()
    assert payment["receipt_id"] is None


def test_paise_arithmetic_odd_amounts(client, accounts):
    structures = client.get("/v1/finance/fee-structures",
                            headers=accounts).json()["fee_structures"]
    grade_v = next(s for s in structures if s["grade"] == "V")
    heads = {i["fee_head_code"]: i["fee_head_id"] for i in grade_v["items"]}
    structure = client.post("/v1/finance/fee-structures", headers=accounts,
                            json={
                                "grade_id": grade_v["grade_id"],
                                "term_id": grade_v["term_id"],
                                "due_date": "2027-02-01",
                                "items": [
                                    {"fee_head_id": heads["TUITION"],
                                     "amount_paise": 33_333},
                                    {"fee_head_id": heads["ACTIVITY"],
                                     "amount_paise": 66_667}]}).json()
    assert structure["total_paise"] == 100_000
    student11 = invoices_by_admission(client, accounts)["MSD1011"]
    generated = client.post("/v1/finance/invoices/generate",
                            headers=accounts, json={
                                "term_id": grade_v["term_id"],
                                "student_id": student11["student_id"],
                                "fee_structure_id": structure["id"],
                                "allow_additional": True}).json()
    invoice = generated["invoices"][0]
    assert invoice["subtotal_paise"] == 100_000
    # 33.33% concession rounds half-up: 100000*3333/10000 = 33330 exactly.
    concession = client.post("/v1/finance/concessions", headers=accounts,
                             json={"student_id": student11["student_id"],
                                   "term_id": grade_v["term_id"],
                                   "concession_type": "percentage",
                                   "percent_bps": 3333,
                                   "reason": "Odd-paise check."})
    # Applies to the earliest-due open invoice for the term (the seeded
    # one), so verify arithmetic on that invoice's concession total.
    assert concession.json()["applied_amount_paise"] == \
        (2_150_000 * 3333 + 5000) // 10000
    pay_one = client.post("/v1/finance/payments", headers=accounts, json={
        "invoice_id": invoice["id"], "amount_paise": 1, "mode": "cash",
        "idempotency_key": "one-paise"})
    assert pay_one.json()["invoice"]["balance_paise"] == 99_999
    assert pay_one.json()["invoice"]["status"] == "partially_paid"


def test_late_fee_only_when_configured(client, accounts):
    structures = client.get("/v1/finance/fee-structures",
                            headers=accounts).json()["fee_structures"]
    grade_v = next(s for s in structures if s["grade"] == "V")
    tuition = next(i for i in grade_v["items"]
                   if i["fee_head_code"] == "TUITION")
    student12 = invoices_by_admission(client, accounts)["MSD1012"]
    # Late fee off (default): past-due invoice is overdue, no charge.
    off = client.post("/v1/finance/fee-structures", headers=accounts, json={
        "grade_id": grade_v["grade_id"], "term_id": grade_v["term_id"],
        "due_date": "2020-01-01",
        "items": [{"fee_head_id": tuition["fee_head_id"],
                   "amount_paise": 10_000}]}).json()
    assert off["late_fee_enabled"] is False
    generated = client.post("/v1/finance/invoices/generate",
                            headers=accounts, json={
                                "term_id": grade_v["term_id"],
                                "student_id": student12["student_id"],
                                "fee_structure_id": off["id"],
                                "allow_additional": True}).json()
    invoice = generated["invoices"][0]
    assert invoice["is_overdue"] is True
    assert invoice["late_fee_paise"] == 0
    assert invoice["total_paise"] == 10_000
    # Late fee configured: assessed once on access past grace, then stable.
    on = client.post("/v1/finance/fee-structures", headers=accounts, json={
        "grade_id": grade_v["grade_id"], "term_id": grade_v["term_id"],
        "due_date": "2020-01-01", "late_fee_enabled": True,
        "late_fee_amount_paise": 12_345, "late_fee_grace_days": 0,
        "items": [{"fee_head_id": tuition["fee_head_id"],
                   "amount_paise": 10_000}]}).json()
    generated = client.post("/v1/finance/invoices/generate",
                            headers=accounts, json={
                                "term_id": grade_v["term_id"],
                                "student_id": student12["student_id"],
                                "fee_structure_id": on["id"],
                                "allow_additional": True}).json()
    invoice = generated["invoices"][0]
    detail = client.get(f"/v1/finance/invoices/{invoice['id']}",
                        headers=accounts).json()
    assert detail["late_fee_paise"] == 12_345
    assert detail["total_paise"] == 22_345
    again = client.get(f"/v1/finance/invoices/{invoice['id']}",
                       headers=accounts).json()
    assert again["late_fee_paise"] == 12_345  # assessed once only


def test_seed_idempotent_m5(client, accounts):
    db = client.session_factory()
    before = {model.__tablename__: db.scalar(
        select(func.count()).select_from(model))
        for model in (FeeInvoice, FeePayment, FeeReceipt)}
    seed_demo(db)
    seed_demo(db)
    after = {model.__tablename__: db.scalar(
        select(func.count()).select_from(model))
        for model in (FeeInvoice, FeePayment, FeeReceipt)}
    db.close()
    assert before == after == {"fee_invoices": 12, "fee_payments": 4,
                               "fee_receipts": 4}
    # Receipt sequence continues after seeded receipts, no renumbering.
    invoice = invoices_by_admission(client, accounts)["MSD1004"]
    payment = client.post("/v1/finance/payments", headers=accounts, json={
        "invoice_id": invoice["id"], "amount_paise": 100, "mode": "cash",
        "idempotency_key": "after-seed"}).json()
    assert payment["receipt_number"] == "RCPT-2026-27-0005"


def test_payment_notification_inbox(client, accounts, guardian):
    invoice = invoices_by_admission(client, accounts)["MSD1001"]
    client.post("/v1/finance/payments", headers=accounts, json={
        "invoice_id": invoice["id"], "amount_paise": 100_000,
        "mode": "cash", "idempotency_key": "notify-1"})
    inbox = client.get("/v1/notifications?category=fee",
                       headers=guardian).json()
    items = inbox["notifications"] if "notifications" in inbox else inbox
    assert any(n["category"] == "fee" for n in items)
    assert all("100000" not in n["body"] and "1,000" not in n["body"]
               for n in items)  # no amounts in previews
    assert all(n["delivery_status"] == "push_disabled" for n in items)

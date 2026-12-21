"""M5 finance: fee heads/structures, concessions, invoices, payments
ledger, receipts, disabled online-payment adapter + webhook scaffold.

Money rules (PRD PAR-05 / ADM-06 / STU-07, plan M5):
- Integer paise everywhere (INR); floats never touch amounts.
- NO real gateway and NO invented school fee policy: seeded structures
  are demo-labelled, late fee is off unless a structure configures it,
  and online initiation returns a disabled, labelled adapter state
  ("online payment not enabled - school to choose provider") with no
  checkout URL and no payment order. A payment can settle only via
  staff-recorded manual payment (accounts/admin) or a signature-verified
  webhook - never from a client callback/redirect.
- Students are read-only (STU-07); guardian pay capability is governed by
  the link's can_pay flag; accounts is the finance operator; principal
  reads; teacher has no fee access at all (403).
- Ledger history is never deleted: reversals/waivers/cancellations are
  status flips with reason + audit, balances recomputed from records.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import CurrentUser, get_current_user, require_roles
from app.core.errors import ApiError, conflict, forbidden, not_found
from app.core.security import utcnow
from app.models import (AcademicYear, AuditEvent, Enrollment, FeeConcession,
                        FeeHead, FeeInvoice, FeeInvoiceLine, FeePayment,
                        FeeReceipt, FeeReceiptCounter, FeeStructure,
                        FeeStructureItem, Grade, Guardian, GuardianStudentLink,
                        PaymentWebhookEvent, Section, Student, Term, User)
from app.modules.audit import record_audit
from app.modules.common import (active_enrollment, get_in_school,
                                section_grade_names,
                                student_profile_for_user)
from app.modules.notifications import create_notification
from app.modules.scope import iso, linked_children, school_today
from app.schemas import (FeeConcessionIn, FeeHeadIn, FeeHeadPatchIn,
                         FeeStructureIn, FeeStructurePatchIn,
                         InvoiceGenerateIn, ManualPaymentIn,
                         OnlinePaymentInitiateIn, ReasonIn)

router = APIRouter(tags=["finance"])

ONLINE_PAYMENT_LABEL = "Online payment not enabled — school to choose provider"
FINANCE_WRITE_ROLES = ("school_admin", "accounts")
FINANCE_STAFF_READ_ROLES = ("school_admin", "accounts", "principal")

require_finance_write = require_roles(*FINANCE_WRITE_ROLES)
require_finance_staff_read = require_roles(*FINANCE_STAFF_READ_ROLES)


def online_payment_state() -> dict:
    """The disabled gateway adapter state, honestly labelled. There is
    no provider, no keys and no checkout until the school chooses one."""
    return {"enabled": False, "status": "disabled",
            "label": ONLINE_PAYMENT_LABEL,
            "message": "Online payment is not enabled. The school has not "
                       "chosen a payment provider yet; fees can be paid "
                       "at the school office and recorded by accounts.",
            "checkout_url": None, "provider": None}


# ------------------------------------------------------------------- scope
def _deny_teacher(current: CurrentUser) -> None:
    if current.active_role == "teacher":
        raise forbidden("Teachers do not have access to fee records.")


def _guardian_link(db: Session, current: CurrentUser,
                   student_id: str) -> GuardianStudentLink | None:
    for link, student in linked_children(db, current.id):
        if student.id == student_id:
            return link
    return None


def resolve_student_access(db: Session, current: CurrentUser,
                           student_id: str) -> tuple[Student, bool | None]:
    """(student, can_pay) for the caller; can_pay is only meaningful for
    guardians (None for staff/student). Cross-child/peer -> 404."""
    _deny_teacher(current)
    student = db.get(Student, student_id or "")
    if student is None or student.school_id != current.school_id:
        raise not_found()
    role = current.active_role
    if role in FINANCE_STAFF_READ_ROLES:
        return student, None
    if role == "student":
        own = student_profile_for_user(db, current.id)
        if own is None or own.id != student.id:
            raise not_found()
        return student, False
    if role == "guardian":
        link = _guardian_link(db, current, student.id)
        if link is None:
            raise not_found()
        return student, bool(link.can_pay)
    raise forbidden()


def resolve_invoice_access(db: Session, current: CurrentUser,
                           invoice_id: str) -> tuple[FeeInvoice, bool | None]:
    _deny_teacher(current)
    invoice = db.get(FeeInvoice, invoice_id or "")
    if invoice is None or invoice.school_id != current.school_id:
        raise not_found()
    _student, can_pay = resolve_student_access(db, current, invoice.student_id)
    return invoice, can_pay


def _student_grade_id(db: Session, student: Student) -> str | None:
    enrollment = active_enrollment(db, student.id)
    if enrollment is None:
        return None
    section = db.get(Section, enrollment.section_id)
    return section.grade_id if section else None


# --------------------------------------------------------------- arithmetic
def invoice_balance(invoice: FeeInvoice) -> int:
    if invoice.status in ("waived", "cancelled"):
        return 0
    return max(invoice.total_paise - invoice.paid_paise, 0)


def is_overdue(invoice: FeeInvoice, today: date | None = None) -> bool:
    today = today or school_today()
    return (invoice.status in ("unpaid", "partially_paid")
            and invoice_balance(invoice) > 0
            and invoice.due_date < today)


def recompute_invoice(db: Session, invoice: FeeInvoice) -> None:
    """Recompute paid/total/status from the ledger (never trust a stored
    balance after a payment, reversal, concession or late-fee change)."""
    invoice.paid_paise = db.scalar(
        select(func.coalesce(func.sum(FeePayment.amount_paise), 0)).where(
            FeePayment.invoice_id == invoice.id,
            FeePayment.status == "recorded")) or 0
    invoice.total_paise = (invoice.subtotal_paise - invoice.concession_paise
                           + invoice.late_fee_paise)
    if invoice.status in ("waived", "cancelled"):
        return
    if invoice.paid_paise >= invoice.total_paise:
        invoice.status = "paid"
    elif invoice.paid_paise > 0:
        invoice.status = "partially_paid"
    else:
        invoice.status = "unpaid"


def refresh_late_fee(db: Session, invoice: FeeInvoice,
                     today: date | None = None) -> bool:
    """Lazily assess the configured flat late fee once, when the invoice
    is open with a balance past due_date + grace. No scheduler exists;
    assessment happens on first access after that date and then stays
    (it is part of the ledger from then on). Returns True if changed."""
    today = today or school_today()
    if (not invoice.late_fee_enabled
            or invoice.late_fee_assessed_at is not None
            or invoice.status not in ("unpaid", "partially_paid")
            or invoice_balance(invoice) <= 0
            or today <= invoice.due_date + timedelta(
                days=invoice.late_fee_grace_days)):
        return False
    invoice.late_fee_paise = invoice.late_fee_amount_paise
    invoice.late_fee_assessed_at = utcnow()
    recompute_invoice(db, invoice)
    return True


def _refresh_and_commit(db: Session, invoices: list[FeeInvoice]) -> None:
    if any([refresh_late_fee(db, inv) for inv in invoices]):
        db.commit()


def concession_amount(concession: FeeConcession, subtotal_paise: int,
                      head_amount_paise: int | None) -> int:
    """Paise value of a concession against an invoice. Percentage rounds
    half-up to whole paise; the result never exceeds its base."""
    base = head_amount_paise if concession.fee_head_id else subtotal_paise
    if base is None or base <= 0:
        return 0
    if concession.concession_type == "percentage":
        amount = (base * concession.percent_bps + 5000) // 10000
    else:
        amount = concession.amount_paise
    return max(0, min(amount, base))


# ---------------------------------------------------------------- numbering
def _next_sequence(db: Session, school_id: str,
                   academic_year_id: str | None, kind: str) -> int:
    counter = db.scalar(select(FeeReceiptCounter).where(
        FeeReceiptCounter.school_id == school_id,
        FeeReceiptCounter.academic_year_id == academic_year_id,
        FeeReceiptCounter.kind == kind))
    if counter is None:
        counter = FeeReceiptCounter(school_id=school_id,
                                    academic_year_id=academic_year_id,
                                    kind=kind, next_number=1)
        db.add(counter)
        db.flush()
    sequence = counter.next_number
    counter.next_number += 1
    db.flush()
    return sequence


def _year_label(db: Session, academic_year_id: str | None) -> str:
    year = db.get(AcademicYear, academic_year_id or "")
    return year.name if year else "NA"


# -------------------------------------------------------------- serializers
def fee_head_out(head: FeeHead) -> dict:
    return {"id": head.id, "name": head.name, "code": head.code,
            "description": head.description, "is_demo": head.is_demo,
            "status": head.status,
            "created_at": iso(head.created_at),
            "updated_at": iso(head.updated_at)}


def structure_out(db: Session, structure: FeeStructure) -> dict:
    items = db.scalars(select(FeeStructureItem).where(
        FeeStructureItem.fee_structure_id == structure.id)
        .order_by(FeeStructureItem.sort_order)).all()
    grade = db.get(Grade, structure.grade_id)
    term = db.get(Term, structure.term_id)
    item_rows = []
    for item in items:
        head = db.get(FeeHead, item.fee_head_id)
        item_rows.append({
            "id": item.id, "fee_head_id": item.fee_head_id,
            "fee_head": head.name if head else None,
            "fee_head_code": head.code if head else None,
            "amount_paise": item.amount_paise,
            "sort_order": item.sort_order})
    return {
        "id": structure.id, "grade_id": structure.grade_id,
        "grade": grade.name if grade else None,
        "term_id": structure.term_id,
        "term": term.name if term else None,
        "academic_year_id": structure.academic_year_id,
        "academic_year": _year_label(db, structure.academic_year_id),
        "name": structure.name, "version": structure.version,
        "due_date": structure.due_date.isoformat(),
        "items": item_rows,
        "total_paise": sum(i["amount_paise"] for i in item_rows),
        "currency": "INR",
        "late_fee_enabled": structure.late_fee_enabled,
        "late_fee_amount_paise": structure.late_fee_amount_paise,
        "late_fee_grace_days": structure.late_fee_grace_days,
        "late_fee_note": ("Demo late-fee configuration - school policy "
                          "not confirmed." if structure.is_demo
                          and structure.late_fee_enabled else
                          None if structure.late_fee_enabled else
                          "Late fee not configured."),
        "is_demo": structure.is_demo, "status": structure.status,
        "created_at": iso(structure.created_at),
        "updated_at": iso(structure.updated_at)}


def concession_out(db: Session, concession: FeeConcession) -> dict:
    head = db.get(FeeHead, concession.fee_head_id or "")
    return {
        "id": concession.id, "student_id": concession.student_id,
        "term_id": concession.term_id,
        "fee_head_id": concession.fee_head_id,
        "fee_head": head.name if head else None,
        "concession_type": concession.concession_type,
        "amount_paise": concession.amount_paise,
        "percent_bps": concession.percent_bps,
        "applied_amount_paise": concession.applied_amount_paise,
        "reason": concession.reason, "status": concession.status,
        "applied_invoice_id": concession.applied_invoice_id,
        "created_by_user_id": concession.created_by_user_id,
        "revoked_at": iso(concession.revoked_at),
        "revoke_reason": concession.revoke_reason,
        "created_at": iso(concession.created_at),
        "updated_at": iso(concession.updated_at)}


def payment_out(db: Session, payment: FeePayment) -> dict:
    receipt = db.scalar(select(FeeReceipt).where(
        FeeReceipt.payment_id == payment.id))
    recorder = db.get(User, payment.recorded_by_user_id or "")
    return {
        "id": payment.id, "invoice_id": payment.invoice_id,
        "student_id": payment.student_id,
        "amount_paise": payment.amount_paise, "currency": payment.currency,
        "channel": payment.channel, "mode": payment.mode,
        "reference": payment.reference,
        "idempotency_key": payment.idempotency_key,
        "status": payment.status,
        "paid_on": payment.paid_on.isoformat() if payment.paid_on else None,
        "recorded_by_user_id": payment.recorded_by_user_id,
        "recorded_by": recorder.display_name if recorder else None,
        "provider": payment.provider,
        "provider_transaction_id": payment.provider_transaction_id,
        "receipt_id": receipt.id if receipt else None,
        "receipt_number": receipt.receipt_number if receipt else None,
        "reversed_at": iso(payment.reversed_at),
        "reversal_reason": payment.reversal_reason,
        "created_at": iso(payment.created_at),
        "updated_at": iso(payment.updated_at)}


def invoice_out(db: Session, invoice: FeeInvoice,
                can_pay: bool | None = None,
                role: str | None = None, detail: bool = True) -> dict:
    student = db.get(Student, invoice.student_id)
    user = db.get(User, student.user_id) if student else None
    enrollment = active_enrollment(db, invoice.student_id)
    section_name, grade_name = section_grade_names(
        db, enrollment.section_id if enrollment else None)
    term = db.get(Term, invoice.term_id)
    out = {
        "id": invoice.id, "invoice_number": invoice.invoice_number,
        "student_id": invoice.student_id,
        "display_name": user.display_name if user else "",
        "admission_no": student.admission_no if student else "",
        "section": section_name, "grade": grade_name,
        "term_id": invoice.term_id, "term": term.name if term else None,
        "academic_year_id": invoice.academic_year_id,
        "academic_year": _year_label(db, invoice.academic_year_id),
        "fee_structure_id": invoice.fee_structure_id,
        "structure_version": invoice.structure_version,
        "currency": invoice.currency,
        "due_date": invoice.due_date.isoformat(),
        "status": invoice.status,
        "is_overdue": is_overdue(invoice),
        "subtotal_paise": invoice.subtotal_paise,
        "concession_paise": invoice.concession_paise,
        "late_fee_paise": invoice.late_fee_paise,
        "late_fee_enabled": invoice.late_fee_enabled,
        "total_paise": invoice.total_paise,
        "paid_paise": invoice.paid_paise,
        "waived_paise": invoice.waived_paise,
        "balance_paise": invoice_balance(invoice),
        "is_demo": invoice.is_demo,
        "waive_reason": invoice.waive_reason,
        "cancel_reason": invoice.cancel_reason,
        "online_payment": online_payment_state(),
        "created_at": iso(invoice.created_at),
        "updated_at": iso(invoice.updated_at),
    }
    if role == "guardian":
        out["can_pay"] = bool(can_pay)
        out["read_only"] = not bool(can_pay)
    elif role == "student":
        # STU-07: student fee view is always read-only, never a Pay action.
        out["can_pay"] = False
        out["read_only"] = True
    elif role is not None:
        out["can_pay"] = role in FINANCE_WRITE_ROLES
        out["read_only"] = role == "principal"
    if detail:
        lines = db.scalars(select(FeeInvoiceLine).where(
            FeeInvoiceLine.invoice_id == invoice.id)
            .order_by(FeeInvoiceLine.sort_order, FeeInvoiceLine.created_at)
        ).all()
        out["lines"] = [{
            "id": line.id, "kind": line.kind, "label": line.label,
            "fee_head_id": line.fee_head_id,
            "concession_id": line.concession_id,
            "amount_paise": line.amount_paise,
            "sort_order": line.sort_order} for line in lines]
        payments = db.scalars(select(FeePayment).where(
            FeePayment.invoice_id == invoice.id)
            .order_by(FeePayment.created_at)).all()
        out["payments"] = [payment_out(db, p) for p in payments]
    return out


def receipt_out(db: Session, receipt: FeeReceipt,
                can_pay: bool | None = None, role: str | None = None) -> dict:
    payment = db.get(FeePayment, receipt.payment_id)
    invoice = db.get(FeeInvoice, receipt.invoice_id)
    out = {
        "id": receipt.id, "receipt_number": receipt.receipt_number,
        "sequence": receipt.sequence,
        "payment_id": receipt.payment_id,
        "invoice_id": receipt.invoice_id,
        "invoice_number": receipt.invoice_number,
        "student_id": receipt.student_id,
        "display_name": receipt.student_name,
        "admission_no": receipt.admission_no,
        "academic_year": _year_label(db, receipt.academic_year_id),
        "amount_paise": receipt.amount_paise, "currency": receipt.currency,
        "mode": receipt.mode, "reference": receipt.reference,
        "channel": payment.channel if payment else None,
        "payment_status": payment.status if payment else None,
        "is_void": bool(payment and payment.status == "reversed"),
        "paid_on": (payment.paid_on.isoformat()
                    if payment and payment.paid_on else None),
        "invoice_status": invoice.status if invoice else None,
        "invoice_balance_paise": (invoice_balance(invoice)
                                  if invoice else None),
        "issued_at": iso(receipt.issued_at),
        "is_demo": bool(invoice and invoice.is_demo),
    }
    if role == "guardian":
        out["can_pay"] = bool(can_pay)
    elif role == "student":
        out["can_pay"] = False
        out["read_only"] = True
    return out


# ------------------------------------------------------------- notifications
def _notify_fee(db: Session, invoice: FeeInvoice, title: str, body: str,
                dedupe_key: str) -> None:
    """In-app inbox record for the student + actively-linked guardians.
    Body stays generic (COMMON-02: no amounts in previews)."""
    student = db.get(Student, invoice.student_id)
    user_ids: set[str] = set()
    if student:
        user_ids.add(student.user_id)
    guardian_ids = db.scalars(select(GuardianStudentLink.guardian_id).where(
        GuardianStudentLink.student_id == invoice.student_id,
        GuardianStudentLink.status == "active")).all()
    for guardian_id in guardian_ids:
        guardian = db.get(Guardian, guardian_id)
        if guardian:
            user_ids.add(guardian.user_id)
    for user_id in sorted(user_ids):
        create_notification(
            db, school_id=invoice.school_id, user_id=user_id, category="fee",
            title=title, body=body, related_type="fee_invoice",
            related_id=invoice.id, student_id=invoice.student_id,
            dedupe_key=dedupe_key)


# --------------------------------------------------------- invoice creation
def _apply_concession(db: Session, concession: FeeConcession,
                      invoice: FeeInvoice) -> int:
    """Snapshot a concession onto an invoice as a negative line. The
    applied amount is capped at the current balance so a concession can
    never create credit or a refund."""
    head_amount = None
    if concession.fee_head_id:
        head_amount = db.scalar(select(func.coalesce(
            func.sum(FeeInvoiceLine.amount_paise), 0)).where(
            FeeInvoiceLine.invoice_id == invoice.id,
            FeeInvoiceLine.fee_head_id == concession.fee_head_id,
            FeeInvoiceLine.kind == "fee")) or 0
    amount = concession_amount(concession, invoice.subtotal_paise, head_amount)
    amount = min(amount, invoice_balance(invoice))
    if amount <= 0:
        return 0
    head = db.get(FeeHead, concession.fee_head_id or "")
    label = "Concession" + (f" ({head.name})" if head else "")
    db.add(FeeInvoiceLine(
        school_id=invoice.school_id, invoice_id=invoice.id,
        fee_head_id=concession.fee_head_id, concession_id=concession.id,
        kind="concession", label=label, amount_paise=-amount,
        sort_order=1000))
    invoice.concession_paise += amount
    concession.applied_amount_paise = amount
    concession.applied_invoice_id = invoice.id
    concession.status = "applied"
    db.flush()
    recompute_invoice(db, invoice)
    return amount


def generate_invoice(db: Session, *, student: Student,
                     structure: FeeStructure, actor_user_id: str | None,
                     due_date: date | None = None
                     ) -> tuple[FeeInvoice, bool]:
    """Create (or return the existing) invoice for student+term+structure
    version. Regeneration from the same version never duplicates."""
    existing = db.scalar(select(FeeInvoice).where(
        FeeInvoice.student_id == student.id,
        FeeInvoice.term_id == structure.term_id,
        FeeInvoice.fee_structure_id == structure.id))
    if existing is not None:
        refresh_late_fee(db, existing)
        return existing, False
    items = db.scalars(select(FeeStructureItem).where(
        FeeStructureItem.fee_structure_id == structure.id)
        .order_by(FeeStructureItem.sort_order)).all()
    sequence = _next_sequence(db, structure.school_id,
                              structure.academic_year_id, "invoice")
    invoice = FeeInvoice(
        school_id=structure.school_id, student_id=student.id,
        term_id=structure.term_id,
        academic_year_id=structure.academic_year_id,
        fee_structure_id=structure.id, structure_version=structure.version,
        invoice_number=(f"INV-{_year_label(db, structure.academic_year_id)}"
                        f"-{sequence:04d}"),
        due_date=due_date or structure.due_date, status="unpaid",
        subtotal_paise=sum(i.amount_paise for i in items),
        late_fee_enabled=structure.late_fee_enabled,
        late_fee_amount_paise=structure.late_fee_amount_paise,
        late_fee_grace_days=structure.late_fee_grace_days,
        is_demo=structure.is_demo, generated_by_user_id=actor_user_id)
    db.add(invoice)
    db.flush()
    for item in items:
        head = db.get(FeeHead, item.fee_head_id)
        db.add(FeeInvoiceLine(
            school_id=structure.school_id, invoice_id=invoice.id,
            fee_head_id=item.fee_head_id, kind="fee",
            label=head.name if head else "Fee",
            amount_paise=item.amount_paise, sort_order=item.sort_order))
    db.flush()
    recompute_invoice(db, invoice)
    # Snapshot any active concessions for this student (+term match, or
    # term-less concessions which apply to the next invoice generated).
    concessions = db.scalars(select(FeeConcession).where(
        FeeConcession.student_id == student.id,
        FeeConcession.status == "active",
        (FeeConcession.term_id.is_(None))
        | (FeeConcession.term_id == structure.term_id))
        .order_by(FeeConcession.created_at)).all()
    for concession in concessions:
        _apply_concession(db, concession, invoice)
    recompute_invoice(db, invoice)
    return invoice, True


def issue_receipt(db: Session, payment: FeePayment,
                  invoice: FeeInvoice) -> FeeReceipt:
    existing = db.scalar(select(FeeReceipt).where(
        FeeReceipt.payment_id == payment.id))
    if existing is not None:
        return existing
    sequence = _next_sequence(db, payment.school_id,
                              payment.academic_year_id, "receipt")
    student = db.get(Student, payment.student_id)
    user = db.get(User, student.user_id) if student else None
    receipt = FeeReceipt(
        school_id=payment.school_id, payment_id=payment.id,
        invoice_id=invoice.id, student_id=payment.student_id,
        academic_year_id=payment.academic_year_id,
        receipt_number=(f"RCPT-{_year_label(db, payment.academic_year_id)}"
                        f"-{sequence:04d}"),
        sequence=sequence, amount_paise=payment.amount_paise,
        mode=payment.mode, reference=payment.reference,
        student_name=user.display_name if user else "",
        admission_no=student.admission_no if student else "",
        invoice_number=invoice.invoice_number, issued_at=utcnow())
    db.add(receipt)
    db.flush()
    return receipt


def settle_payment(db: Session, payment: FeePayment,
                   invoice: FeeInvoice) -> FeeReceipt:
    """Mark a payment recorded, issue its receipt, recompute balance."""
    payment.status = "recorded"
    if payment.paid_on is None:
        payment.paid_on = school_today()
    db.flush()
    receipt = issue_receipt(db, payment, invoice)
    recompute_invoice(db, invoice)
    return receipt


def _check_payable(invoice: FeeInvoice, amount_paise: int) -> None:
    if invoice.status in ("waived", "cancelled"):
        raise conflict(f"Invoice is {invoice.status}; payments cannot be "
                       "recorded against it.")
    balance = invoice_balance(invoice)
    if amount_paise > balance:
        raise ApiError(422, "validation_error",
                       "Payment exceeds the invoice balance "
                       f"({balance} paise). Overpayment is not accepted.",
                       {"amount_paise": [f"exceeds balance {balance}"]})


def record_manual_payment(db: Session, *, invoice: FeeInvoice,
                          amount_paise: int, mode: str,
                          reference: str | None, idempotency_key: str,
                          actor_user_id: str | None,
                          paid_on: date | None = None
                          ) -> tuple[FeePayment, bool]:
    """Staff-recorded manual payment. Returns (payment, created);
    replaying the same idempotency key returns the original entry."""
    existing = db.scalar(select(FeePayment).where(
        FeePayment.school_id == invoice.school_id,
        FeePayment.idempotency_key == idempotency_key))
    if existing is not None:
        if (existing.invoice_id != invoice.id
                or existing.amount_paise != amount_paise
                or existing.mode != mode):
            raise conflict("Idempotency key was already used for a "
                           "different payment.")
        return existing, False
    refresh_late_fee(db, invoice)
    _check_payable(invoice, amount_paise)
    payment = FeePayment(
        school_id=invoice.school_id, invoice_id=invoice.id,
        student_id=invoice.student_id,
        academic_year_id=invoice.academic_year_id,
        amount_paise=amount_paise, channel="manual", mode=mode,
        reference=reference, idempotency_key=idempotency_key,
        status="pending", paid_on=paid_on or school_today(),
        recorded_by_user_id=actor_user_id)
    db.add(payment)
    db.flush()
    settle_payment(db, payment, invoice)
    return payment, True


# ---------------------------------------------------------------- summaries
def fees_summary_for_student(db: Session, student_id: str) -> dict:
    invoices = db.scalars(select(FeeInvoice).where(
        FeeInvoice.student_id == student_id)).all()
    _refresh_and_commit(db, invoices)
    open_invoices = [i for i in invoices
                     if i.status in ("unpaid", "partially_paid")
                     and invoice_balance(i) > 0]
    open_invoices.sort(key=lambda i: (i.due_date, i.invoice_number))
    next_due = open_invoices[0] if open_invoices else None
    return {
        "currency": "INR",
        "outstanding_paise": sum(invoice_balance(i) for i in open_invoices),
        "open_invoices": len(open_invoices),
        "overdue_count": sum(1 for i in open_invoices if is_overdue(i)),
        "next_due_date": next_due.due_date.isoformat() if next_due else None,
        "next_due_amount_paise": (invoice_balance(next_due)
                                  if next_due else None),
        "next_due_invoice_id": next_due.id if next_due else None,
        "online_payment": online_payment_state(),
    }


def finance_school_summary(db: Session, school_id: str) -> dict:
    invoices = db.scalars(select(FeeInvoice).where(
        FeeInvoice.school_id == school_id)).all()
    _refresh_and_commit(db, invoices)
    open_invoices = [i for i in invoices
                     if i.status in ("unpaid", "partially_paid")
                     and invoice_balance(i) > 0]
    today = school_today()
    collections = db.scalars(select(FeePayment).where(
        FeePayment.school_id == school_id,
        FeePayment.status == "recorded",
        FeePayment.paid_on == today)).all()
    return {
        "currency": "INR",
        "collections_today_paise": sum(p.amount_paise for p in collections),
        "collections_today_count": len(collections),
        "outstanding_total_paise": sum(invoice_balance(i)
                                       for i in open_invoices),
        "open_invoices": len(open_invoices),
        "overdue_count": sum(1 for i in open_invoices if is_overdue(i)),
        "invoices_by_status": {
            status: sum(1 for i in invoices if i.status == status)
            for status in ("unpaid", "partially_paid", "paid", "waived",
                           "cancelled")},
        "online_payment": online_payment_state(),
    }


# ---------------------------------------------------------------- fee heads
@router.get("/finance/fee-heads")
def list_fee_heads(current: CurrentUser = Depends(
                       require_finance_staff_read),
                   db: Session = Depends(get_db)):
    heads = db.scalars(select(FeeHead).where(
        FeeHead.school_id == current.school_id)
        .order_by(FeeHead.code)).all()
    return {"fee_heads": [fee_head_out(h) for h in heads]}


@router.post("/finance/fee-heads", status_code=201)
def create_fee_head(payload: FeeHeadIn, request: Request,
                    current: CurrentUser = Depends(require_finance_write),
                    db: Session = Depends(get_db)):
    duplicate = db.scalar(select(FeeHead).where(
        FeeHead.school_id == current.school_id,
        FeeHead.code == payload.code))
    if duplicate is not None:
        raise conflict("A fee head with this code already exists.")
    head = FeeHead(school_id=current.school_id, name=payload.name,
                   code=payload.code, description=payload.description,
                   is_demo=payload.is_demo)
    db.add(head)
    db.flush()
    record_audit(db, current, "fee_head.create", "fee_head", head.id,
                 {"code": head.code, "name": head.name}, request)
    db.commit()
    return fee_head_out(head)


@router.patch("/finance/fee-heads/{head_id}")
def patch_fee_head(head_id: str, payload: FeeHeadPatchIn, request: Request,
                   current: CurrentUser = Depends(require_finance_write),
                   db: Session = Depends(get_db)):
    head = get_in_school(db, FeeHead, head_id, current.school_id)
    before = fee_head_out(head)
    for field in ("name", "description", "is_demo", "status"):
        value = getattr(payload, field)
        if value is not None:
            setattr(head, field, value)
    db.flush()
    record_audit(db, current, "fee_head.update", "fee_head", head.id,
                 {"before": before, "after": fee_head_out(head)}, request)
    db.commit()
    return fee_head_out(head)


@router.delete("/finance/fee-heads/{head_id}")
def deactivate_fee_head(head_id: str, request: Request,
                        current: CurrentUser = Depends(require_finance_write),
                        db: Session = Depends(get_db)):
    """Deactivate (never hard-delete: issued invoices reference heads)."""
    head = get_in_school(db, FeeHead, head_id, current.school_id)
    head.status = "inactive"
    db.flush()
    record_audit(db, current, "fee_head.deactivate", "fee_head", head.id,
                 {"code": head.code}, request)
    db.commit()
    return fee_head_out(head)


# ------------------------------------------------------------ fee structures
def _validate_structure_items(db: Session, school_id: str, items) -> None:
    seen: set[str] = set()
    for item in items:
        if item.fee_head_id in seen:
            raise ApiError(422, "validation_error",
                           "Duplicate fee head in structure items.",
                           {"items": ["duplicate fee_head_id"]})
        seen.add(item.fee_head_id)
        head = db.get(FeeHead, item.fee_head_id)
        if head is None or head.school_id != school_id:
            raise not_found()
        if head.status != "active":
            raise ApiError(422, "validation_error",
                           f"Fee head {head.code} is inactive.",
                           {"items": [f"inactive fee head {head.code}"]})


def _validate_late_fee(enabled: bool, amount: int) -> None:
    if enabled and amount <= 0:
        raise ApiError(422, "validation_error",
                       "late_fee_amount_paise must be > 0 when late fee "
                       "is enabled.",
                       {"late_fee_amount_paise": ["must be > 0"]})


@router.get("/finance/fee-structures")
def list_fee_structures(grade_id: str = "", term_id: str = "",
                        status: str = "",
                        current: CurrentUser = Depends(
                            require_finance_staff_read),
                        db: Session = Depends(get_db)):
    query = select(FeeStructure).where(
        FeeStructure.school_id == current.school_id)
    if grade_id:
        query = query.where(FeeStructure.grade_id == grade_id)
    if term_id:
        query = query.where(FeeStructure.term_id == term_id)
    if status:
        query = query.where(FeeStructure.status == status)
    rows = db.scalars(query.order_by(FeeStructure.created_at)).all()
    return {"fee_structures": [structure_out(db, s) for s in rows]}


@router.post("/finance/fee-structures", status_code=201)
def create_fee_structure(payload: FeeStructureIn, request: Request,
                         current: CurrentUser = Depends(
                             require_finance_write),
                         db: Session = Depends(get_db)):
    grade = get_in_school(db, Grade, payload.grade_id, current.school_id)
    term = get_in_school(db, Term, payload.term_id, current.school_id)
    _validate_structure_items(db, current.school_id, payload.items)
    _validate_late_fee(payload.late_fee_enabled,
                       payload.late_fee_amount_paise)
    previous = db.scalars(select(FeeStructure).where(
        FeeStructure.school_id == current.school_id,
        FeeStructure.grade_id == grade.id,
        FeeStructure.term_id == term.id)).all()
    version = max((s.version for s in previous), default=0) + 1
    for old in previous:
        if old.status == "active":
            old.status = "superseded"
    structure = FeeStructure(
        school_id=current.school_id, grade_id=grade.id, term_id=term.id,
        academic_year_id=term.academic_year_id, name=payload.name,
        version=version, due_date=payload.due_date,
        late_fee_enabled=payload.late_fee_enabled,
        late_fee_amount_paise=(payload.late_fee_amount_paise
                               if payload.late_fee_enabled else 0),
        late_fee_grace_days=payload.late_fee_grace_days,
        is_demo=payload.is_demo, status="active",
        created_by_user_id=current.id)
    db.add(structure)
    db.flush()
    for order, item in enumerate(payload.items):
        db.add(FeeStructureItem(
            school_id=current.school_id, fee_structure_id=structure.id,
            fee_head_id=item.fee_head_id, amount_paise=item.amount_paise,
            sort_order=order))
    db.flush()
    record_audit(db, current, "fee_structure.create", "fee_structure",
                 structure.id,
                 {"grade_id": grade.id, "term_id": term.id,
                  "version": version,
                  "total_paise": sum(i.amount_paise for i in payload.items),
                  "late_fee_enabled": payload.late_fee_enabled,
                  "is_demo": payload.is_demo}, request)
    db.commit()
    return structure_out(db, structure)


@router.get("/finance/fee-structures/{structure_id}")
def get_fee_structure(structure_id: str,
                      current: CurrentUser = Depends(
                          require_finance_staff_read),
                      db: Session = Depends(get_db)):
    structure = get_in_school(db, FeeStructure, structure_id,
                              current.school_id)
    return structure_out(db, structure)


@router.patch("/finance/fee-structures/{structure_id}")
def patch_fee_structure(structure_id: str, payload: FeeStructurePatchIn,
                        request: Request,
                        current: CurrentUser = Depends(
                            require_finance_write),
                        db: Session = Depends(get_db)):
    structure = get_in_school(db, FeeStructure, structure_id,
                              current.school_id)
    before = structure_out(db, structure)
    has_invoices = db.scalar(select(FeeInvoice.id).where(
        FeeInvoice.fee_structure_id == structure.id)) is not None
    substantive = any(getattr(payload, f) is not None for f in (
        "due_date", "items", "late_fee_enabled", "late_fee_amount_paise",
        "late_fee_grace_days"))
    if has_invoices and substantive:
        raise conflict("Invoices already exist from this structure "
                       "version; create a new structure version instead "
                       "of editing amounts/dates.")
    if payload.items is not None:
        _validate_structure_items(db, current.school_id, payload.items)
        for old in db.scalars(select(FeeStructureItem).where(
                FeeStructureItem.fee_structure_id == structure.id)).all():
            db.delete(old)
        db.flush()
        for order, item in enumerate(payload.items):
            db.add(FeeStructureItem(
                school_id=current.school_id, fee_structure_id=structure.id,
                fee_head_id=item.fee_head_id,
                amount_paise=item.amount_paise, sort_order=order))
    for field in ("name", "due_date", "late_fee_enabled",
                  "late_fee_amount_paise", "late_fee_grace_days", "is_demo",
                  "status"):
        value = getattr(payload, field)
        if value is not None:
            setattr(structure, field, value)
    if not structure.late_fee_enabled:
        structure.late_fee_amount_paise = 0
    _validate_late_fee(structure.late_fee_enabled,
                       structure.late_fee_amount_paise)
    db.flush()
    record_audit(db, current, "fee_structure.update", "fee_structure",
                 structure.id,
                 {"before_total_paise": before["total_paise"],
                  "after": structure_out(db, structure)}, request)
    db.commit()
    return structure_out(db, structure)


@router.delete("/finance/fee-structures/{structure_id}")
def deactivate_fee_structure(structure_id: str, request: Request,
                             current: CurrentUser = Depends(
                                 require_finance_write),
                             db: Session = Depends(get_db)):
    structure = get_in_school(db, FeeStructure, structure_id,
                              current.school_id)
    structure.status = "inactive"
    db.flush()
    record_audit(db, current, "fee_structure.deactivate", "fee_structure",
                 structure.id, {"version": structure.version}, request)
    db.commit()
    return structure_out(db, structure)


# --------------------------------------------------------------- concessions
@router.get("/finance/concessions")
def list_concessions(student_id: str = "", status: str = "",
                     current: CurrentUser = Depends(
                         require_finance_staff_read),
                     db: Session = Depends(get_db)):
    query = select(FeeConcession).where(
        FeeConcession.school_id == current.school_id)
    if student_id:
        query = query.where(FeeConcession.student_id == student_id)
    if status:
        query = query.where(FeeConcession.status == status)
    rows = db.scalars(query.order_by(FeeConcession.created_at)).all()
    return {"concessions": [concession_out(db, c) for c in rows]}


@router.post("/finance/concessions", status_code=201)
def create_concession(payload: FeeConcessionIn, request: Request,
                      current: CurrentUser = Depends(require_finance_write),
                      db: Session = Depends(get_db)):
    student = get_in_school(db, Student, payload.student_id,
                            current.school_id)
    if payload.term_id:
        get_in_school(db, Term, payload.term_id, current.school_id)
    if payload.fee_head_id:
        get_in_school(db, FeeHead, payload.fee_head_id, current.school_id)
    if payload.concession_type == "fixed" and payload.amount_paise <= 0:
        raise ApiError(422, "validation_error",
                       "amount_paise must be > 0 for a fixed concession.",
                       {"amount_paise": ["must be > 0"]})
    if payload.concession_type == "percentage" and payload.percent_bps <= 0:
        raise ApiError(422, "validation_error",
                       "percent_bps must be > 0 for a percentage "
                       "concession.", {"percent_bps": ["must be > 0"]})
    concession = FeeConcession(
        school_id=current.school_id, student_id=student.id,
        term_id=payload.term_id, fee_head_id=payload.fee_head_id,
        concession_type=payload.concession_type,
        amount_paise=payload.amount_paise, percent_bps=payload.percent_bps,
        reason=payload.reason, status="active",
        created_by_user_id=current.id)
    db.add(concession)
    db.flush()
    # Apply immediately to an existing open invoice (term-matched when a
    # term is given, else the earliest-due open invoice); otherwise it
    # stays active and snapshots onto the next generated invoice.
    query = select(FeeInvoice).where(
        FeeInvoice.student_id == student.id,
        FeeInvoice.status.in_(("unpaid", "partially_paid")))
    if payload.term_id:
        query = query.where(FeeInvoice.term_id == payload.term_id)
    open_invoices = db.scalars(query.order_by(FeeInvoice.due_date)).all()
    applied = 0
    for invoice in open_invoices:
        refresh_late_fee(db, invoice)
        if invoice_balance(invoice) > 0:
            applied = _apply_concession(db, concession, invoice)
            break
    record_audit(db, current, "fee_concession.create", "fee_concession",
                 concession.id,
                 {"student_id": student.id, "term_id": payload.term_id,
                  "concession_type": payload.concession_type,
                  "amount_paise": payload.amount_paise,
                  "percent_bps": payload.percent_bps,
                  "applied_amount_paise": applied,
                  "applied_invoice_id": concession.applied_invoice_id,
                  "reason": payload.reason}, request)
    db.commit()
    return concession_out(db, concession)


@router.post("/finance/concessions/{concession_id}/revoke")
def revoke_concession(concession_id: str, payload: ReasonIn,
                      request: Request,
                      current: CurrentUser = Depends(require_finance_write),
                      db: Session = Depends(get_db)):
    concession = get_in_school(db, FeeConcession, concession_id,
                               current.school_id)
    if concession.status == "revoked":
        return concession_out(db, concession)
    if concession.status == "applied" and concession.applied_invoice_id:
        invoice = db.get(FeeInvoice, concession.applied_invoice_id)
        if invoice is not None and invoice.status in ("paid", "waived",
                                                      "cancelled"):
            raise conflict("Concession is applied to a closed invoice "
                           "and cannot be revoked.")
        if invoice is not None:
            # Reversing line keeps the ledger visible; nothing is deleted.
            db.add(FeeInvoiceLine(
                school_id=invoice.school_id, invoice_id=invoice.id,
                fee_head_id=concession.fee_head_id,
                concession_id=concession.id, kind="concession",
                label="Concession revoked",
                amount_paise=concession.applied_amount_paise,
                sort_order=1001))
            invoice.concession_paise -= concession.applied_amount_paise
            db.flush()
            recompute_invoice(db, invoice)
    concession.status = "revoked"
    concession.revoked_by_user_id = current.id
    concession.revoked_at = utcnow()
    concession.revoke_reason = payload.reason
    db.flush()
    record_audit(db, current, "fee_concession.revoke", "fee_concession",
                 concession.id,
                 {"student_id": concession.student_id,
                  "applied_amount_paise": concession.applied_amount_paise,
                  "reason": payload.reason}, request)
    db.commit()
    return concession_out(db, concession)


# ------------------------------------------------------------------ invoices
def _active_structure(db: Session, school_id: str, grade_id: str | None,
                      term_id: str) -> FeeStructure | None:
    if not grade_id:
        return None
    return db.scalar(select(FeeStructure).where(
        FeeStructure.school_id == school_id,
        FeeStructure.grade_id == grade_id,
        FeeStructure.term_id == term_id,
        FeeStructure.status == "active")
        .order_by(FeeStructure.version.desc()))


@router.post("/finance/invoices/generate")
def generate_invoices(payload: InvoiceGenerateIn, request: Request,
                      current: CurrentUser = Depends(require_finance_write),
                      db: Session = Depends(get_db)):
    term = get_in_school(db, Term, payload.term_id, current.school_id)
    structure = None
    if payload.fee_structure_id:
        structure = get_in_school(db, FeeStructure,
                                  payload.fee_structure_id,
                                  current.school_id)
        if structure.term_id != term.id:
            raise ApiError(422, "validation_error",
                           "Fee structure belongs to a different term.",
                           {"fee_structure_id": ["term mismatch"]})
        if structure.status != "active":
            raise ApiError(422, "validation_error",
                           "Fee structure is not active.",
                           {"fee_structure_id": ["not active"]})
    single = payload.student_id is not None
    if single:
        students = [get_in_school(db, Student, payload.student_id,
                                  current.school_id)]
    elif payload.section_id:
        section = get_in_school(db, Section, payload.section_id,
                                current.school_id)
        student_ids = db.scalars(select(Enrollment.student_id).where(
            Enrollment.section_id == section.id,
            Enrollment.status == "active")).all()
        students = [s for s in (db.get(Student, sid) for sid in student_ids)
                    if s is not None]
    elif payload.grade_id:
        grade = get_in_school(db, Grade, payload.grade_id, current.school_id)
        section_ids = db.scalars(select(Section.id).where(
            Section.grade_id == grade.id)).all()
        student_ids = db.scalars(select(Enrollment.student_id).where(
            Enrollment.section_id.in_(section_ids),
            Enrollment.status == "active")).all() if section_ids else []
        students = [s for s in (db.get(Student, sid) for sid in student_ids)
                    if s is not None]
    else:
        raise ApiError(422, "validation_error",
                       "Provide student_id, section_id or grade_id.",
                       {"student_id": ["scope required"]})
    created: list[FeeInvoice] = []
    existing: list[FeeInvoice] = []
    skipped: list[dict] = []
    for student in students:
        grade_id = _student_grade_id(db, student)
        use_structure = structure or _active_structure(
            db, current.school_id, grade_id, term.id)
        if use_structure is None:
            if single:
                raise ApiError(422, "validation_error",
                               "No active fee structure for this student's "
                               "grade and term.",
                               {"term_id": ["no active fee structure"]})
            skipped.append({"student_id": student.id,
                            "reason": "no_active_structure"})
            continue
        if grade_id is not None and use_structure.grade_id != grade_id:
            if single:
                raise ApiError(422, "validation_error",
                               "Fee structure grade does not match the "
                               "student's grade.",
                               {"fee_structure_id": ["grade mismatch"]})
            skipped.append({"student_id": student.id,
                            "reason": "grade_mismatch"})
            continue
        already = db.scalar(select(FeeInvoice).where(
            FeeInvoice.student_id == student.id,
            FeeInvoice.term_id == term.id,
            FeeInvoice.fee_structure_id == use_structure.id))
        if already is not None:
            refresh_late_fee(db, already)
            existing.append(already)
            continue
        if not payload.allow_additional:
            open_other = db.scalar(select(FeeInvoice.id).where(
                FeeInvoice.student_id == student.id,
                FeeInvoice.term_id == term.id,
                FeeInvoice.status.in_(("unpaid", "partially_paid"))))
            if open_other is not None:
                skipped.append({"student_id": student.id,
                                "reason": "open_invoice_exists"})
                continue
        invoice, was_created = generate_invoice(
            db, student=student, structure=use_structure,
            actor_user_id=current.id, due_date=payload.due_date)
        (created if was_created else existing).append(invoice)
    record_audit(db, current, "fee_invoice.generate", "fee_invoice", "",
                 {"term_id": term.id, "created": len(created),
                  "existing": len(existing), "skipped": len(skipped)},
                 request)
    db.commit()
    body = {"created_count": len(created), "existing_count": len(existing),
            "skipped": skipped,
            "invoices": [invoice_out(db, i, role=current.active_role)
                         for i in created + existing]}
    return JSONResponse(status_code=201 if created else 200, content=body)


@router.get("/finance/invoices")
def list_invoices(student_id: str = "", term_id: str = "", status: str = "",
                  section_id: str = "", grade_id: str = "",
                  current: CurrentUser = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    _deny_teacher(current)
    role = current.active_role
    if role == "student":
        own = student_profile_for_user(db, current.id)
        if own is None or (student_id and student_id != own.id):
            raise not_found()
        student_ids = [own.id]
    elif role == "guardian":
        linked = {s.id: link for link, s in linked_children(db, current.id)}
        if student_id and student_id not in linked:
            raise not_found()
        student_ids = [student_id] if student_id else list(linked)
    elif role in FINANCE_STAFF_READ_ROLES:
        student_ids = [student_id] if student_id else None
    else:
        raise forbidden()
    query = select(FeeInvoice).where(
        FeeInvoice.school_id == current.school_id)
    if student_ids is not None:
        query = query.where(FeeInvoice.student_id.in_(student_ids))
    if term_id:
        query = query.where(FeeInvoice.term_id == term_id)
    if status:
        query = query.where(FeeInvoice.status == status)
    if section_id or grade_id:
        enrollment_query = select(Enrollment.student_id).where(
            Enrollment.status == "active")
        if section_id:
            get_in_school(db, Section, section_id, current.school_id)
            enrollment_query = enrollment_query.where(
                Enrollment.section_id == section_id)
        if grade_id:
            get_in_school(db, Grade, grade_id, current.school_id)
            section_ids = db.scalars(select(Section.id).where(
                Section.grade_id == grade_id)).all()
            enrollment_query = enrollment_query.where(
                Enrollment.section_id.in_(section_ids))
        scoped = set(db.scalars(enrollment_query).all())
        query = query.where(FeeInvoice.student_id.in_(scoped))
    invoices = db.scalars(query.order_by(FeeInvoice.due_date,
                                         FeeInvoice.invoice_number)).all()
    _refresh_and_commit(db, invoices)
    if status:  # late-fee refresh may have changed derived status
        invoices = [i for i in invoices if i.status == status]
    can_pay_map: dict[str, bool] = {}
    if role == "guardian":
        can_pay_map = {s.id: bool(link.can_pay)
                       for link, s in linked_children(db, current.id)}
    return {"invoices": [
        invoice_out(db, i, can_pay=can_pay_map.get(i.student_id), role=role)
        for i in invoices],
        "online_payment": online_payment_state()}


@router.get("/finance/invoices/{invoice_id}")
def get_invoice(invoice_id: str,
                current: CurrentUser = Depends(get_current_user),
                db: Session = Depends(get_db)):
    invoice, can_pay = resolve_invoice_access(db, current, invoice_id)
    _refresh_and_commit(db, [invoice])
    return invoice_out(db, invoice, can_pay=can_pay,
                       role=current.active_role)


@router.post("/finance/invoices/{invoice_id}/waive")
def waive_invoice(invoice_id: str, payload: ReasonIn, request: Request,
                  current: CurrentUser = Depends(require_finance_write),
                  db: Session = Depends(get_db)):
    invoice = get_in_school(db, FeeInvoice, invoice_id, current.school_id)
    if invoice.status == "waived":
        return invoice_out(db, invoice, role=current.active_role)
    refresh_late_fee(db, invoice)
    if invoice.status not in ("unpaid", "partially_paid"):
        raise conflict(f"Only an open invoice can be waived "
                       f"(status is {invoice.status}).")
    invoice.waived_paise = invoice_balance(invoice)
    invoice.status = "waived"
    invoice.waived_by_user_id = current.id
    invoice.waived_at = utcnow()
    invoice.waive_reason = payload.reason
    db.flush()
    record_audit(db, current, "fee_invoice.waive", "fee_invoice", invoice.id,
                 {"student_id": invoice.student_id,
                  "waived_paise": invoice.waived_paise,
                  "reason": payload.reason}, request)
    db.commit()
    return invoice_out(db, invoice, role=current.active_role)


@router.post("/finance/invoices/{invoice_id}/cancel")
def cancel_invoice(invoice_id: str, payload: ReasonIn, request: Request,
                   current: CurrentUser = Depends(require_finance_write),
                   db: Session = Depends(get_db)):
    invoice = get_in_school(db, FeeInvoice, invoice_id, current.school_id)
    if invoice.status == "cancelled":
        return invoice_out(db, invoice, role=current.active_role)
    recompute_invoice(db, invoice)
    if invoice.paid_paise > 0:
        raise conflict("Invoice has recorded payments; reverse them "
                       "before cancelling.")
    if invoice.status not in ("unpaid",):
        raise conflict(f"Only an unpaid invoice can be cancelled "
                       f"(status is {invoice.status}).")
    invoice.status = "cancelled"
    invoice.cancelled_by_user_id = current.id
    invoice.cancelled_at = utcnow()
    invoice.cancel_reason = payload.reason
    db.flush()
    record_audit(db, current, "fee_invoice.cancel", "fee_invoice", invoice.id,
                 {"student_id": invoice.student_id,
                  "reason": payload.reason}, request)
    db.commit()
    return invoice_out(db, invoice, role=current.active_role)


# ------------------------------------------------------------------ payments
@router.post("/finance/payments")
def record_payment(payload: ManualPaymentIn, request: Request,
                   current: CurrentUser = Depends(require_finance_write),
                   db: Session = Depends(get_db)):
    invoice = get_in_school(db, FeeInvoice, payload.invoice_id,
                            current.school_id)
    if payload.paid_on and payload.paid_on > school_today():
        raise ApiError(422, "validation_error",
                       "paid_on cannot be in the future.",
                       {"paid_on": ["future date"]})
    payment, created = record_manual_payment(
        db, invoice=invoice, amount_paise=payload.amount_paise,
        mode=payload.mode, reference=payload.reference,
        idempotency_key=payload.idempotency_key, actor_user_id=current.id,
        paid_on=payload.paid_on)
    if created:
        record_audit(db, current, "fee_payment.record", "fee_payment",
                     payment.id,
                     {"invoice_id": invoice.id,
                      "student_id": invoice.student_id,
                      "amount_paise": payment.amount_paise,
                      "mode": payment.mode,
                      "reference": payment.reference}, request)
        _notify_fee(db, invoice, "Fee payment recorded",
                    "A fee payment was recorded at the school office. "
                    "Open the portal to view the receipt.",
                    f"fee-payment-{payment.id}")
    db.commit()
    body = payment_out(db, payment)
    body["invoice"] = invoice_out(db, invoice, role=current.active_role)
    body["idempotent_replay"] = not created
    return JSONResponse(status_code=201 if created else 200, content=body)


@router.get("/finance/payments")
def list_payments(invoice_id: str = "", student_id: str = "",
                  status: str = "",
                  current: CurrentUser = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    _deny_teacher(current)
    role = current.active_role
    if invoice_id:
        invoice, _can_pay = resolve_invoice_access(db, current, invoice_id)
        student_ids = [invoice.student_id]
    elif role == "student":
        own = student_profile_for_user(db, current.id)
        if own is None or (student_id and student_id != own.id):
            raise not_found()
        student_ids = [own.id]
    elif role == "guardian":
        linked = {s.id for _link, s in linked_children(db, current.id)}
        if student_id and student_id not in linked:
            raise not_found()
        student_ids = [student_id] if student_id else list(linked)
    elif role in FINANCE_STAFF_READ_ROLES:
        student_ids = [student_id] if student_id else None
    else:
        raise forbidden()
    query = select(FeePayment).where(
        FeePayment.school_id == current.school_id)
    if student_ids is not None:
        query = query.where(FeePayment.student_id.in_(student_ids))
    if invoice_id:
        query = query.where(FeePayment.invoice_id == invoice_id)
    if status:
        query = query.where(FeePayment.status == status)
    payments = db.scalars(query.order_by(FeePayment.created_at)).all()
    return {"payments": [payment_out(db, p) for p in payments]}


@router.get("/finance/payments/{payment_id}")
def get_payment(payment_id: str,
                current: CurrentUser = Depends(get_current_user),
                db: Session = Depends(get_db)):
    _deny_teacher(current)
    payment = db.get(FeePayment, payment_id or "")
    if payment is None or payment.school_id != current.school_id:
        raise not_found()
    resolve_student_access(db, current, payment.student_id)
    return payment_out(db, payment)


@router.post("/finance/payments/{payment_id}/reverse")
def reverse_payment(payment_id: str, payload: ReasonIn, request: Request,
                    current: CurrentUser = Depends(require_finance_write),
                    db: Session = Depends(get_db)):
    payment = get_in_school(db, FeePayment, payment_id, current.school_id)
    invoice = db.get(FeeInvoice, payment.invoice_id)
    if payment.status == "reversed":
        body = payment_out(db, payment)
        body["invoice"] = invoice_out(db, invoice,
                                      role=current.active_role)
        body["idempotent_replay"] = True
        return body
    if payment.status != "recorded":
        raise conflict(f"Only a recorded payment can be reversed "
                       f"(status is {payment.status}).")
    if invoice is not None and invoice.status in ("waived", "cancelled"):
        raise conflict("Invoice is closed; payment cannot be reversed.")
    payment.status = "reversed"
    payment.reversed_by_user_id = current.id
    payment.reversed_at = utcnow()
    payment.reversal_reason = payload.reason
    db.flush()
    if invoice is not None:
        recompute_invoice(db, invoice)
        _notify_fee(db, invoice, "Fee payment reversed",
                    "A recorded fee payment was reversed by the school "
                    "office. Open the portal for details.",
                    f"fee-payment-reversed-{payment.id}")
    record_audit(db, current, "fee_payment.reverse", "fee_payment",
                 payment.id,
                 {"invoice_id": payment.invoice_id,
                  "student_id": payment.student_id,
                  "amount_paise": payment.amount_paise,
                  "reason": payload.reason}, request)
    db.commit()
    body = payment_out(db, payment)
    body["invoice"] = invoice_out(db, invoice, role=current.active_role)
    body["idempotent_replay"] = False
    return body


# ------------------------------------------------------------------ receipts
@router.get("/receipts/{receipt_id}")
def get_receipt(receipt_id: str,
                current: CurrentUser = Depends(get_current_user),
                db: Session = Depends(get_db)):
    _deny_teacher(current)
    receipt = db.get(FeeReceipt, receipt_id or "")
    if receipt is None or receipt.school_id != current.school_id:
        raise not_found()
    _student, can_pay = resolve_student_access(db, current,
                                               receipt.student_id)
    return receipt_out(db, receipt, can_pay=can_pay,
                       role=current.active_role)


# ------------------------------------------------------------- family views
def _fees_for_student(db: Session, current: CurrentUser, student: Student,
                      can_pay: bool | None) -> dict:
    invoices = db.scalars(select(FeeInvoice).where(
        FeeInvoice.student_id == student.id)
        .order_by(FeeInvoice.due_date, FeeInvoice.invoice_number)).all()
    _refresh_and_commit(db, invoices)
    payments = db.scalars(select(FeePayment).where(
        FeePayment.student_id == student.id)
        .order_by(FeePayment.created_at)).all()
    summary = fees_summary_for_student(db, student.id)
    return {
        "student_id": student.id,
        "admission_no": student.admission_no,
        "can_pay": (bool(can_pay) if current.active_role == "guardian"
                    else False),
        "read_only": current.active_role != "guardian" or not can_pay,
        "summary": summary,
        "invoices": [invoice_out(db, i, can_pay=can_pay,
                                 role=current.active_role)
                     for i in invoices],
        "payments": [payment_out(db, p) for p in payments],
        "online_payment": online_payment_state(),
    }


@router.get("/fees/me")
def fees_me(current: CurrentUser = Depends(require_roles("student")),
            db: Session = Depends(get_db)):
    student = student_profile_for_user(db, current.id)
    if student is None:
        raise not_found()
    return _fees_for_student(db, current, student, False)


@router.get("/fees/students/{student_id}")
def fees_for_student(student_id: str,
                     current: CurrentUser = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    student, can_pay = resolve_student_access(db, current, student_id)
    return _fees_for_student(db, current, student, can_pay)


@router.get("/finance/summary")
def finance_summary(current: CurrentUser = Depends(
                        require_finance_staff_read),
                    db: Session = Depends(get_db)):
    return finance_school_summary(db, current.school_id)


# ------------------------------------------------------- online (disabled)
@router.get("/finance/online-payment/status")
def online_payment_status(current: CurrentUser = Depends(get_current_user)):
    _deny_teacher(current)
    return online_payment_state()


@router.post("/finance/online-payments/initiate")
def initiate_online_payment(payload: OnlinePaymentInitiateIn,
                            current: CurrentUser = Depends(get_current_user),
                            db: Session = Depends(get_db)):
    """Disabled adapter: validates who may pay, then honestly reports
    that online payment is not enabled. Creates NO order, NO checkout
    URL and NO payment record - nothing can settle from this call."""
    _deny_teacher(current)
    if current.active_role == "student":
        raise forbidden("Student fee view is read-only (STU-07); "
                        "students cannot pay.")
    if current.active_role != "guardian":
        raise forbidden("Only a guardian with payment permission can "
                        "initiate online payment; staff record manual "
                        "payments at the office.")
    invoice, can_pay = resolve_invoice_access(db, current, payload.invoice_id)
    if not can_pay:
        raise forbidden("You do not have payment permission for this "
                        "child (can_pay is off).")
    _refresh_and_commit(db, [invoice])
    amount = payload.amount_paise or invoice_balance(invoice)
    return {
        **online_payment_state(),
        "invoice_id": invoice.id,
        "student_id": invoice.student_id,
        "amount_paise": amount,
        "balance_paise": invoice_balance(invoice),
        "currency": "INR",
        "can_pay": True,
        "payment_order_id": None,
    }


# ------------------------------------------------------------------ webhook
def _webhook_audit(db: Session, school_id: str | None, action: str,
                   payment_id: str, metadata: dict) -> None:
    db.add(AuditEvent(
        school_id=school_id or "", actor_user_id=None,
        actor_label="payment_webhook", action=action,
        target_type="fee_payment", target_id=str(payment_id),
        meta=json.dumps(metadata), request_id=""))


@router.post("/payments/webhook")
async def payment_webhook(request: Request,
                          db: Session = Depends(get_db)):
    """Provider webhook scaffold. Settlement ONLY from a signature-
    verified delivery (HMAC-SHA256 of the raw body with the school-owned
    PAYMENT_WEBHOOK_SECRET; header X-Payment-Signature, optional
    'sha256=' prefix). Unset secret = disabled (503, labelled). Event
    ids dedupe: a duplicate delivery allocates once, one receipt.
    No real provider is configured; payloads in tests are synthetic."""
    secret = settings.payment_webhook_secret
    if not secret:
        raise ApiError(503, "payment_webhook_disabled",
                       "Payment webhook is not enabled — school to choose "
                       "provider and set PAYMENT_WEBHOOK_SECRET.",
                       retryable=False)
    raw = await request.body()
    signature = request.headers.get("x-payment-signature", "")
    if signature.startswith("sha256="):
        signature = signature[len("sha256="):]
    expected = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    if not signature or not hmac.compare_digest(signature, expected):
        raise ApiError(401, "invalid_signature",
                       "Webhook signature verification failed.")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise ApiError(400, "bad_request", "Webhook body is not JSON.")
    data = payload.get("data") if isinstance(payload.get("data"), dict) \
        else payload
    event_id = str(payload.get("event_id") or payload.get("id") or "")
    event_type = str(payload.get("type") or payload.get("event_type") or "")
    if not event_id:
        raise ApiError(422, "validation_error",
                       "event_id is required for dedupe.",
                       {"event_id": ["required"]})
    existing_event = db.scalar(select(PaymentWebhookEvent).where(
        PaymentWebhookEvent.provider_event_id == event_id))
    if existing_event is not None:
        return {"status": "duplicate", "event_id": event_id,
                "original_status": existing_event.status,
                "payment_id": existing_event.payment_id}
    payload_hash = hashlib.sha256(raw).hexdigest()

    def record_event(status: str, payment: FeePayment | None,
                     detail: str) -> PaymentWebhookEvent:
        event = PaymentWebhookEvent(
            school_id=payment.school_id if payment else None,
            provider_event_id=event_id, event_type=event_type,
            status=status, payment_id=payment.id if payment else None,
            payload_hash=payload_hash, detail=detail[:500])
        db.add(event)
        db.flush()
        return event

    outcome = str(data.get("status") or "").lower()
    settling = outcome in ("captured", "success", "succeeded", "paid",
                           "settled") or event_type.endswith(
                               ("captured", "succeeded", "paid"))
    failing = outcome in ("failed", "failure") or event_type.endswith(
        "failed")
    payment = None
    order_ref = data.get("payment_order_id") or data.get("provider_order_id")
    if order_ref:
        payment = db.get(FeePayment, str(order_ref)) or db.scalar(
            select(FeePayment).where(
                FeePayment.provider_order_id == str(order_ref)))
    if not settling and not failing:
        record_event("processed", payment, "ignored_unknown_outcome")
        db.commit()
        return {"status": "ignored", "event_id": event_id,
                "detail": "Unknown outcome; nothing settled."}
    if failing:
        if payment is not None and payment.status == "pending":
            payment.status = "failed"
            db.flush()
        record_event("processed", payment, "payment_failed")
        db.commit()
        return {"status": "processed", "event_id": event_id,
                "payment_id": payment.id if payment else None,
                "payment_status": payment.status if payment else None}
    # Settling path.
    amount = data.get("amount_paise")
    if payment is not None and payment.status == "recorded":
        record_event("processed", payment, "already_settled")
        db.commit()
        return {"status": "duplicate", "event_id": event_id,
                "payment_id": payment.id, "payment_status": "recorded"}
    if payment is not None and payment.status in ("reversed", "failed"):
        record_event("rejected", payment, f"payment_{payment.status}")
        db.commit()
        raise conflict(f"Payment is {payment.status}; webhook cannot "
                       "settle it.")
    invoice = None
    if payment is not None:
        invoice = db.get(FeeInvoice, payment.invoice_id)
        if amount is not None and int(amount) != payment.amount_paise:
            record_event("rejected", payment, "amount_mismatch")
            db.commit()
            raise ApiError(422, "validation_error",
                           "Webhook amount does not match the payment "
                           "order amount.",
                           {"amount_paise": ["amount mismatch"]})
        amount = payment.amount_paise
    else:
        invoice_id = data.get("invoice_id")
        invoice = db.get(FeeInvoice, str(invoice_id or ""))
        if invoice is None:
            record_event("rejected", None, "unknown_invoice")
            db.commit()
            raise not_found("Invoice not found for webhook settlement.")
        if not isinstance(amount, int) or isinstance(amount, bool) \
                or amount <= 0:
            record_event("rejected", None, "invalid_amount")
            db.commit()
            raise ApiError(422, "validation_error",
                           "amount_paise must be a positive integer.",
                           {"amount_paise": ["positive integer required"]})
    refresh_late_fee(db, invoice)
    try:
        _check_payable(invoice, int(amount))
    except ApiError:
        record_event("rejected", payment, "overpay_or_closed_invoice")
        db.commit()
        raise
    if payment is None:
        provider_txn = str(data.get("provider_transaction_id")
                           or event_id)
        duplicate_txn = db.scalar(select(FeePayment).where(
            FeePayment.school_id == invoice.school_id,
            FeePayment.provider_transaction_id == provider_txn))
        if duplicate_txn is not None:
            record_event("processed", duplicate_txn,
                         "duplicate_provider_transaction")
            db.commit()
            return {"status": "duplicate", "event_id": event_id,
                    "payment_id": duplicate_txn.id,
                    "payment_status": duplicate_txn.status}
        payment = FeePayment(
            school_id=invoice.school_id, invoice_id=invoice.id,
            student_id=invoice.student_id,
            academic_year_id=invoice.academic_year_id,
            amount_paise=int(amount), channel="online", mode="online",
            reference=data.get("reference"),
            idempotency_key=f"webhook:{event_id}", status="pending",
            provider=str(data.get("provider") or "webhook"),
            provider_order_id=(str(order_ref) if order_ref else None),
            provider_transaction_id=provider_txn)
        db.add(payment)
        db.flush()
    else:
        payment.provider_transaction_id = (
            payment.provider_transaction_id
            or (str(data["provider_transaction_id"])
                if data.get("provider_transaction_id") else None))
    receipt = settle_payment(db, payment, invoice)
    record_event("processed", payment, "settled")
    _webhook_audit(db, invoice.school_id, "fee_payment.webhook_settled",
                   payment.id,
                   {"invoice_id": invoice.id, "event_id": event_id,
                    "amount_paise": payment.amount_paise,
                    "receipt_number": receipt.receipt_number})
    _notify_fee(db, invoice, "Fee payment received",
                "An online fee payment was confirmed. Open the portal "
                "to view the receipt.", f"fee-payment-{payment.id}")
    db.commit()
    return {"status": "processed", "event_id": event_id,
            "payment_id": payment.id, "payment_status": payment.status,
            "receipt_id": receipt.id,
            "receipt_number": receipt.receipt_number,
            "invoice_id": invoice.id, "invoice_status": invoice.status,
            "balance_paise": invoice_balance(invoice)}

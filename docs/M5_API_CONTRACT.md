# M5 API Contract (backend step 1: fees, invoices, payments, receipts) — v1

Base: `/v1`. JSON. Bearer access token (M2 auth unchanged). Error envelope everywhere:
`{"error": {"code": str, "message": str, "field_errors": {}, "request_id": str, "retryable": bool}}`
Roles: `student | guardian | teacher | school_admin | principal | accounts`. The JWT
**active role** authorises each request; object scope (actively-linked child, self) is
checked server-side on every call. Tampered/out-of-scope IDs → `404` (existence not
leaked), except roles with no access to a whole surface → `403` (see matrix). Dates are
`YYYY-MM-DD`; datetimes ISO-8601 with offset. "Today" is the school timezone
(`SCHOOL_TIMEZONE`, default `Asia/Kolkata`). List endpoints are unpaginated (demo scale,
same as M2–M4). API version `0.5.0-m5`.

## Decisions (read first — payment honesty rules)

- **Money is integer paise, INR, everywhere.** Every amount field ends in `_paise` and is
  an integer; floats, zero/negative payment amounts and overpayments are rejected (`422`).
  Clients format ₹ for display; the server never rounds money except percentage
  concessions (half-up to whole paise, below).
- **No real gateway, no keys, no invented school fee policy.** The school has not chosen
  a payment provider (PRD §16). Online initiation is a **disabled, labelled adapter**:
  it returns `enabled:false`, label *"Online payment not enabled — school to choose
  provider"*, `checkout_url:null`, `payment_order_id:null`, and creates **no** order and
  **no** payment record. Nothing can settle from a client callback/redirect (PRD PAR-05).
- **Settlement has exactly two sources:** (1) a manual payment recorded by accounts/admin
  at the office (cash / cheque / UPI-at-office / bank transfer) with a receipt, or
  (2) a **signature-verified webhook** (scaffold below). Seeded fee amounts/structures
  are synthetic and `is_demo:true`; they are not the school's fee policy.
- **Student fees are read-only** (PRD STU-07): students see their own breakdown/status,
  `can_pay:false`, `read_only:true`, and every pay/write attempt is `403`. Guardian pay
  capability is governed per child by the link's **`can_pay`** flag (exposed in fee and
  dashboard responses); a guardian without it can view but not initiate. **Accounts is
  the finance operator** (full finance read/write, still no academic access); **principal
  reads** finance, writes `403`; **teacher has no fee access at all** (`403` on every fee
  endpoint, no fee keys on the teacher dashboard).
- **Late fee only if configured.** Default off. A structure may configure a flat
  `late_fee_amount_paise` + `late_fee_grace_days`; the config is snapshotted onto each
  invoice at generation. It is assessed **once**, lazily on first access after
  `due_date + grace` while a balance remains (no scheduler exists), then stays in the
  ledger. The seeded grade-VIII demo structure enables a demo-labelled late fee so the
  mechanism is visible; grade V is off. This is not a school late-fee policy.
- **Ledger history is never deleted.** Reversals, waivers, cancellations and concession
  revocations are status flips / reversing lines with mandatory reason + audit. Balances
  are always recomputed from recorded (non-reversed) payments. Receipts are immutable
  snapshots; a reversed payment's receipt remains readable with `is_void:true`.
- **Maker-checker is not yet enforced** (PRD ADM-06 wants it for concessions/refunds):
  M5 records actor + reason + audit for every privileged action, but a second approver
  is a later step — labelled gap, needs school policy.

## Authz matrix (summary)

| Surface | student | guardian | teacher | school_admin | principal | accounts |
|---|---|---|---|---|---|---|
| Fee heads / structures read | 403 | 403 | 403 | ✔ | ✔ read | ✔ |
| Fee heads / structures write | 403 | 403 | 403 | ✔ | 403 | ✔ |
| Concessions list | 403 | 403 | 403 | ✔ | ✔ read | ✔ |
| Concession create / revoke | 403 | 403 | 403 | ✔ | 403 | ✔ |
| Invoice generate / waive / cancel | 403 | 403 | 403 | ✔ | 403 | ✔ |
| Invoice list / detail | own only (peer 404) | linked children (else 404) | 403 | ✔ | ✔ read | ✔ |
| Manual payment record / reverse | 403 | 403 | 403 | ✔ | 403 | ✔ |
| Payment list / detail, receipt | own only | linked child | 403 | ✔ | ✔ read | ✔ |
| `GET /fees/me`, `/fees/students/{id}` | self | linked child | 403 | ✔ | ✔ read | ✔ |
| Online initiation | 403 (read-only) | `can_pay` child only (else 403; unlinked 404) | 403 | 403 (record manual instead) | 403 | 403 |
| `GET /finance/summary` | 403 | 403 | 403 | ✔ | ✔ read | ✔ |
| `POST /payments/webhook` | provider-authenticated (HMAC), no user token | | | | | |
| `GET /dashboard` additions | `fees` dues summary | per-child `fees` + `can_pay` | unchanged, **no fee keys** | `fees` school summary | same, `read_only:true` | `fees` collections/outstanding |

## Fee heads & structures (configuration)

```json
// fee head
{"id","name","code","description","is_demo","status":"active"|"inactive"}
// fee structure (one grade + term, versioned)
{"id","grade_id","grade","term_id","term","academic_year_id","academic_year",
 "name","version","due_date","currency":"INR",
 "items":[{"id","fee_head_id","fee_head","fee_head_code","amount_paise","sort_order"}],
 "total_paise","late_fee_enabled","late_fee_amount_paise","late_fee_grace_days",
 "late_fee_note","is_demo","status":"active"|"inactive"|"superseded"}
```

- `GET /finance/fee-heads`, `POST /finance/fee-heads` `{name, code, description?,
  is_demo?}` (`201`; duplicate code `409`), `PATCH /finance/fee-heads/{id}`,
  `DELETE /finance/fee-heads/{id}` — deactivates (never hard-deletes; issued invoices
  reference heads). Admin/accounts write, principal read. Audited.
- `GET /finance/fee-structures?grade_id=&term_id=&status=`,
  `GET /finance/fee-structures/{id}` — staff finance read.
- `POST /finance/fee-structures` `{grade_id, term_id, name?, due_date,
  items:[{fee_head_id, amount_paise}], late_fee_enabled?, late_fee_amount_paise?,
  late_fee_grace_days?, is_demo?}` → `201`. Creating a structure for a grade+term that
  already has an active one **supersedes** it (`version` = previous max + 1); invoices
  keep pointing at the version they were generated from. Validation: unknown grade/term/
  head `404`, duplicate or inactive head in items `422`, late fee enabled with amount
  ≤ 0 `422`. Audited (`fee_structure.create`).
- `PATCH /finance/fee-structures/{id}` — full edit only while **no invoices** exist from
  it; once invoices exist, amount/date/late-fee changes are `409` (create a new version
  instead — issued invoices are snapshots and never rewrite). Name/demo/status edits
  remain allowed. Audited with before/after.
- `DELETE /finance/fee-structures/{id}` — deactivates (`status:"inactive"`); generation
  from a non-active structure is `422`.

## Concessions

```json
{"id","student_id","term_id","fee_head_id","fee_head",
 "concession_type":"fixed"|"percentage","amount_paise","percent_bps",
 "applied_amount_paise","reason","status":"active"|"applied"|"revoked",
 "applied_invoice_id","created_by_user_id","revoked_at","revoke_reason"}
```

- `GET /finance/concessions?student_id=&status=` — staff finance read.
- `POST /finance/concessions` `{student_id, term_id?, fee_head_id?,
  concession_type?, amount_paise?, percent_bps?, reason}` → `201`. Admin/accounts;
  reason mandatory. `fixed` = paise off; `percentage` = basis points (10000 = 100%) off
  the subtotal, or off one fee head's line when `fee_head_id` is set, rounded half-up.
  If an open invoice already exists (term-matched when `term_id` given, else earliest-due
  open), it applies immediately as a negative snapshot line, **capped at the current
  balance** (a concession never creates credit/refund); otherwise it stays `active` and
  snapshots onto the next generated invoice (`term_id:null` = next invoice any term).
  Audited (`fee_concession.create`, reason + applied amount).
- `POST /finance/concessions/{id}/revoke` `{reason}` — removes the effect from an open
  invoice via a reversing line (ledger stays visible), recomputes balance; applied to a
  closed (paid/waived/cancelled) invoice → `409`; already revoked → idempotent `200`.
  Audited.

## Invoices

States: `unpaid | partially_paid | paid | waived | cancelled`. The first three are
derived from balance (`total_paise = subtotal − concessions + assessed late fee`;
`balance_paise = total − paid`, 0 when waived/cancelled). **`is_overdue` is derived**
(open + balance > 0 + `due_date` before school-today), never stored.

```json
{"id","invoice_number":"INV-2026-27-0001","student_id","display_name",
 "admission_no","section","grade","term_id","term","academic_year",
 "fee_structure_id","structure_version","currency":"INR","due_date","status",
 "is_overdue","subtotal_paise","concession_paise","late_fee_paise",
 "late_fee_enabled","total_paise","paid_paise","waived_paise","balance_paise",
 "is_demo","waive_reason","cancel_reason",
 "online_payment":{disabled adapter state},
 "can_pay","read_only",                       // caller-context flags
 "lines":[{"id","kind":"fee"|"concession","label","fee_head_id",
            "concession_id","amount_paise","sort_order"}],
 "payments":[payment objects]}
```

- `POST /finance/invoices/generate` `{term_id, student_id? | section_id? | grade_id,
  fee_structure_id?, due_date?, allow_additional?}` — admin/accounts. Resolves the
  active structure for each student's grade+term (or the given structure; term/grade
  mismatch for a single student → `422`, in bulk → skipped with reason). **Idempotency
  rules:** an existing invoice for the same student + term + structure version is
  returned as existing, never duplicated (unique constraint backs this), even if
  waived/cancelled — it is not resurrected. A *different* structure version may bill
  again, but if another **open** invoice exists for the student+term the student is
  skipped (`reason:"open_invoice_exists"`, anti-double-billing) unless
  `allow_additional:true`. Line items snapshot head labels + amounts at generation;
  active concessions snapshot as negative lines. Response
  `{created_count, existing_count, skipped:[{student_id, reason}], invoices:[…]}`
  (`201` if any created, else `200`). Audited.
- `GET /finance/invoices?student_id=&term_id=&status=&section_id=&grade_id=` — scoped
  per matrix (student own, guardian linked children, staff all). Includes
  `online_payment` disabled state; guardian rows carry per-child `can_pay`.
- `GET /finance/invoices/{id}` — detail with lines + payments (scoped; cross-child 404).
- `POST /finance/invoices/{id}/waive` `{reason}` — open invoice only; records
  `waived_paise` = balance at waiver; already waived → idempotent; paid/cancelled →
  `409`. Payments against a waived/cancelled invoice → `409`. Audited.
- `POST /finance/invoices/{id}/cancel` `{reason}` — unpaid with no recorded payments
  only (reverse payments first, else `409`); already cancelled → idempotent. Audited.

## Payments ledger & receipts

```json
// payment
{"id","invoice_id","student_id","amount_paise","currency":"INR",
 "channel":"manual"|"online","mode":"cash"|"cheque"|"upi_office"|"bank_transfer"|"online",
 "reference","idempotency_key","status":"pending"|"recorded"|"reversed"|"failed",
 "paid_on","recorded_by_user_id","recorded_by","provider",
 "provider_transaction_id","receipt_id","receipt_number",
 "reversed_at","reversal_reason"}
// receipt (immutable snapshot)
{"id","receipt_number":"RCPT-2026-27-0001","sequence","payment_id","invoice_id",
 "invoice_number","student_id","display_name","admission_no","academic_year",
 "amount_paise","currency","mode","reference","channel","payment_status",
 "is_void","paid_on","invoice_status","invoice_balance_paise","issued_at","is_demo"}
```

- `POST /finance/payments` `{invoice_id, amount_paise, mode, reference?,
  idempotency_key, paid_on?}` — admin/accounts manual recording. Partial payments
  allowed; **overpay → `422`**; waived/cancelled invoice → `409`; future `paid_on` →
  `422` (backdating a cheque received earlier is allowed). **Idempotency:** replaying
  the same key with the same invoice/amount/mode returns the original (`200`,
  `idempotent_replay:true`, no duplicate allocation or receipt); same key with different
  details → `409`. On settle a receipt is issued and the family gets a generic in-app
  `fee` notification (no amounts in the body, `push_disabled`). Response is the payment
  plus `invoice` (updated balance/status). Audited (`fee_payment.record`).
- `GET /finance/payments?invoice_id=&student_id=&status=`,
  `GET /finance/payments/{id}` — scoped per matrix.
- `POST /finance/payments/{id}/reverse` `{reason}` — admin/accounts; recorded payments
  only; balance recomputed, receipt kept but `is_void:true`; already reversed →
  idempotent `200`; pending/failed → `409`. Audited (`fee_payment.reverse`).
- `GET /receipts/{id}` — receipt data for guardian (linked child), student (own),
  accounts/admin/principal; teacher `403`, other family `404`. Receipt numbers are
  **sequential per school + academic year** (`RCPT-<year>-<seq:04d>`, counter table;
  invoice numbers likewise `INV-<year>-<seq:04d>`). Numbers are never reused, including
  after reversal.

## Family fee views

- `GET /fees/me` (student) and `GET /fees/students/{student_id}` (per matrix) →
  `{student_id, admission_no, can_pay, read_only,
  summary:{currency, outstanding_paise, open_invoices, overdue_count, next_due_date,
  next_due_amount_paise, next_due_invoice_id, online_payment},
  invoices:[…], payments:[…], online_payment:{…}}`.
- `GET /finance/summary` (admin/accounts/principal) →
  `{currency, collections_today_paise, collections_today_count,
  outstanding_total_paise, open_invoices, overdue_count, invoices_by_status,
  online_payment}`. Collections today = recorded payments with `paid_on` = school-today
  (a same-day reversal removes it; backdated entries count on their `paid_on`).

## Online payment (disabled adapter) & webhook scaffold

- `GET /finance/online-payment/status` → `{enabled:false, status:"disabled",
  label:"Online payment not enabled — school to choose provider", message,
  checkout_url:null, provider:null}` (teacher `403`).
- `POST /finance/online-payments/initiate` `{invoice_id, amount_paise?}` — guardian
  with `can_pay` for that child only (student/staff `403`, unlinked child `404`,
  `can_pay` off `403`). Returns the disabled state plus `invoice_id`, `amount_paise`
  (requested or balance), `balance_paise`, `can_pay:true`, `payment_order_id:null`.
  **No order, checkout URL or payment record is created.**
- `POST /payments/webhook` — provider-authenticated scaffold, no user token:
  - `PAYMENT_WEBHOOK_SECRET` unset (default) → `503` `payment_webhook_disabled`,
    labelled. Setting it enables **signature verification only**; it does not enable
    checkout or any real gateway. The secret is school-owned, set in the host console,
    never committed.
  - Signature: `X-Payment-Signature: sha256=<hex HMAC-SHA256 of raw body>` (prefix
    optional); invalid/missing → `401`.
  - Payload (synthetic in tests; final shape depends on the chosen provider):
    `{event_id, type, data:{status:"captured"|"failed", invoice_id?,
    payment_order_id?|provider_order_id?, amount_paise?,
    provider_transaction_id?, provider?, reference?}}` (`data` may be flattened).
  - **Dedupe:** `event_id` is unique — a duplicate delivery returns
    `{status:"duplicate", original_status, payment_id}` and allocates nothing. A repeat
    `provider_transaction_id` under a new event also dedupes. Duplicate webhook = one
    allocation + one receipt (plan M5 exit criterion).
  - Settlement: matches a `pending` online payment by order id (amount must match, else
    `422` + event recorded `rejected`), or — webhook-first reconciliation — creates the
    online payment from `invoice_id` + `amount_paise` when no order exists. Overpay /
    closed invoice → `422`, event recorded `rejected`, nothing allocated. On settle:
    receipt issued, balance recomputed, audit (`fee_payment.webhook_settled`, actor
    `payment_webhook`), generic family notification. `failed` outcome marks a pending
    order `failed` (no receipt). Unknown outcomes are recorded and ignored (`200`).

## Dashboard additions (`GET /dashboard`, backward compatible)

All M3/M4 keys unchanged. Additions, computed from the DB:

- **student**: `student.fees` + top-level `fees` —
  `{currency, outstanding_paise, open_invoices, overdue_count, next_due_date,
  next_due_amount_paise, next_due_invoice_id, online_payment}`.
- **guardian**: same `fees` inside each `children[]` block (per linked child, no
  sibling mixing), alongside existing `can_pay`/`can_pickup`.
- **school_admin / principal**: `fees` school summary (collections today, outstanding
  total, overdue/open counts, invoices by status); principal `read_only:true` unchanged.
- **accounts**: `fees` school summary added; `read_only` is now **`false`** (accounts
  is the finance operator from M5 — the one intentional value change); still no
  attendance/academic keys.
- **teacher**: unchanged — no fee keys anywhere.

## Notifications (additions)

New category `fee` (in-app inbox; `delivery_status:"push_disabled"`). Created on manual
payment recorded, payment reversal and webhook settlement for the student +
actively-linked guardians; dedupe keys make replays idempotent. Bodies are generic
(PRD COMMON-02: no amounts/identity in previews). Invoice generation does not notify.

## Seed additions (synthetic, idempotent)

Re-running `python -m app.seed` creates no duplicates and never overwrites existing
rows; no notifications are backfilled. M5 adds, for Term 2: 3 demo fee heads
(Tuition/Transport/Activity), 2 demo structures (grade VIII ₹26,000 total with
demo-labelled late fee ₹500 after 7 grace days; grade V ₹21,500, late fee off; both due
seed-day + 14), invoices for all 12 seeded students (mix: 2 paid, 2 partially paid,
1 with a ₹2,000 demo concession, 2 overdue in VIII-B — one past late-fee grace), and
4 staff-recorded manual payments with receipts `RCPT-2026-27-0001…0004` (one dated
seed-day, so accounts collections-today is non-zero). Due dates are relative to seed
day, so states hold on a fresh seed; re-seeding an old DB does not move them. Demo
accounts unchanged (`*@demo.msd` / `Demo@12345`); `accounts@demo.msd` is now the
finance operator. Demo check: `student@demo.msd` outstanding = 1,600,000 paise;
school outstanding = 23,000,000 paise; collections today = 1,000,000 paise.

## Migration & configuration

Alembic `0004` adds the ten M5 tables (`fee_heads`, `fee_structures`,
`fee_structure_items`, `fee_invoices`, `fee_concessions`, `fee_invoice_lines`,
`fee_payments`, `fee_receipt_counters`, `fee_receipts`, `payment_webhook_events`) in
FK-safe order; `create_all` still works for SQLite dev/tests. New optional env var
`PAYMENT_WEBHOOK_SECRET` (unset = webhook disabled; see `.env.example`). API version
`0.5.0-m5`.

## Honest gaps (M5 step 1)

- **No real payment gateway** — provider, checkout, UPI/card collection, settlement
  account and reconciliation owner are school decisions (PRD §16). Initiation is a
  labelled disabled adapter; the webhook is a verified scaffold tested only with
  synthetic signed payloads. No reconciliation queue/report yet: rejected webhook
  events are stored (`payment_webhook_events`) but there is no operator UI or
  settlement-file matching.
- **No maker-checker** on concessions/reversals/waivers yet (actor + reason + audit
  only), no refunds (reversal is the correction path; money-back-to-guardian workflow
  needs school policy), no installment plans (partial payments against one invoice
  cover the demo need), no receipt PDF (JSON shape is printable-ready), no fee
  reminders/dunning.
- Late-fee assessment is lazy (on access) rather than scheduled; a flat amount only
  (no per-day/percentage accrual) until the school confirms policy. Concessions cap at
  the current balance instead of creating credit balances.
- Android/admin UIs do not yet expose fees — backend API only in this step.
- Push/SMS/email remain disabled adapters; Postgres path unchanged from M2–M4
  (implemented, not yet run against real Postgres); migration `0004` verified on SQLite
  (fresh + upgrade from `0003`).

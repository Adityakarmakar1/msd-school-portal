export type Role =
  | 'student'
  | 'guardian'
  | 'teacher'
  | 'school_admin'
  | 'principal'
  | 'accounts';

export interface User {
  id: string;
  display_name: string;
  identifier: string;
  roles: Role[];
  active_role: Role;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface DashboardData {
  students: number;
  guardians: number;
  staff: number;
  sections: number;
  subjects: number;
  pending_invites: number;
  timetable: { status: string; version: number | string };
}

export interface Student {
  id: string;
  user_id: string;
  display_name: string;
  identifier: string;
  admission_no?: string | null;
  section?: string | null;
  section_id?: string | null;
  grade?: string | null;
  status?: string | null;
  account_status?: string | null;
}

export interface Guardian {
  id: string;
  user_id: string;
  display_name: string;
  identifier: string;
  email?: string | null;
  phone?: string | null;
  children_count?: number;
  account_status?: string | null;
}

export interface StaffMember {
  user_id: string;
  display_name: string;
  identifier: string;
  roles: Role[];
  assignments_count?: number;
  account_status?: string | null;
}

export interface GuardianLink {
  id: string;
  guardian_id: string;
  student_id: string;
  relationship?: string | null;
  can_pay: boolean;
  can_pickup: boolean;
  status: string;
  // Optional denormalised names, if the backend includes them.
  student_name?: string | null;
  guardian_name?: string | null;
  admission_no?: string | null;
  section?: string | null;
  grade?: string | null;
}

export interface ImportRow {
  row_number: number;
  status: 'ok' | 'duplicate' | 'error' | string;
  errors: string[];
  data: Record<string, unknown>;
}

export interface ImportResult {
  summary: { total: number; ok: number; duplicates: number; errors: number };
  rows: ImportRow[];
  created?: number;
  skipped?: number;
}

export interface AcademicYear {
  id: string;
  name: string;
  starts_on?: string | null;
  ends_on?: string | null;
  is_current?: boolean;
}

export interface Term {
  id: string;
  academic_year_id: string;
  name: string;
  starts_on?: string | null;
  ends_on?: string | null;
}

export interface Grade {
  id: string;
  name: string;
  sort_order?: number;
}

export interface Section {
  id: string;
  grade_id: string;
  name: string;
  capacity?: number | null;
}

export interface Subject {
  id: string;
  name: string;
  code?: string | null;
}

export interface TimetablePeriod {
  id: string;
  section_id: string;
  section?: string | null;
  grade?: string | null;
  subject?: string | null;
  teacher?: string | null;
  teacher_user_id?: string | null;
  day_of_week: number;
  period_no: number;
  start_time: string;
  end_time: string;
  room?: string | null;
}

export interface TimetableData {
  version: { id: string; number: number | string; status: string } | null;
  periods: TimetablePeriod[];
}

export interface AuditEvent {
  id: string;
  actor: string;
  action: string;
  target_type?: string | null;
  target_id?: string | null;
  created_at: string;
  metadata?: Record<string, unknown> | null;
}

export interface Activation {
  activation_token: string;
  activation_expires_at?: string | null;
}

/* ---------- M3: attendance, notices, calendar, role dashboard ---------- */

export type AudienceType = 'whole_school' | 'grade' | 'section' | 'role';

export type AttendanceStatus = 'present' | 'absent' | 'late' | 'leave';
export type SessionStatus = 'draft' | 'submitted' | 'locked';
export type SectionDayStatus = SessionStatus | 'not_started';

export interface AttendanceCounts {
  present: number;
  absent: number;
  late: number;
  leave: number;
  marked: number;
  unmarked: number;
  total: number;
}

export interface SectionDay {
  section_id: string;
  section: string | null;
  grade: string | null;
  date: string;
  session_id: string | null;
  status: SectionDayStatus;
  counts: AttendanceCounts;
}

export interface AttendanceOverview {
  date: string;
  sections: SectionDay[];
  totals: {
    sections: number;
    submitted: number;
    locked: number;
    draft: number;
    not_started: number;
    submitted_or_locked: number;
    pending: number;
  };
}

export interface RosterEntry {
  student_id: string;
  display_name: string;
  admission_no: string | null;
  status: AttendanceStatus | null;
  note: string | null;
}

export interface AttendanceSession {
  id: string;
  section_id: string;
  section: string | null;
  grade: string | null;
  date: string;
  status: SessionStatus;
  counts: AttendanceCounts;
  roster: RosterEntry[];
  created_by_user_id: string | null;
  submitted_by_user_id: string | null;
  submitted_at: string | null;
  locked_by_user_id: string | null;
  locked_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface Notice {
  id: string;
  title: string;
  body: string | null;
  category: string;
  audience_type: AudienceType;
  audience_ref: string | null;
  audience_label: string | null;
  status: 'draft' | 'published';
  pinned: boolean;
  requires_ack: boolean;
  author_user_id: string;
  author: string | null;
  publish_at: string | null;
  published_at: string | null;
  expires_at: string | null;
  is_expired: boolean;
  is_scheduled: boolean;
  is_read: boolean;
  read_at: string | null;
  acknowledged_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface NoticePayload {
  title: string;
  body?: string;
  category?: string;
  audience_type: AudienceType;
  audience_ref: string | null;
  pinned: boolean;
  requires_ack: boolean;
  publish_at?: string | null;
  expires_at?: string | null;
  publish?: boolean;
}

export interface CalendarEvent {
  id: string;
  title: string;
  description: string | null;
  category: string;
  starts_at: string;
  ends_at: string;
  all_day: boolean;
  location: string | null;
  audience_type: AudienceType;
  audience_ref: string | null;
  audience_label: string | null;
  status: 'draft' | 'published';
  author_user_id: string;
  author: string | null;
  created_at: string;
  updated_at: string;
}

export interface CalendarEventPayload {
  title: string;
  description?: string | null;
  category?: string;
  starts_at: string;
  ends_at: string;
  all_day: boolean;
  location?: string | null;
  audience_type: AudienceType;
  audience_ref: string | null;
  status: 'draft' | 'published';
}

/** GET /dashboard — shape varies by active role (M3 contract). */
export interface RoleDashboard {
  role: Role;
  date: string;
  unread_notifications: number;
  unread_notices: number;
  latest_notices: Notice[];
  upcoming_events: CalendarEvent[];
  read_only?: boolean;
  // admin / principal (+ accounts gets students/sections only)
  students?: number;
  guardians?: number;
  staff?: number;
  sections?: number;
  subjects?: number;
  pending_invites?: number;
  timetable?: { status: string; version: number | string };
  attendance_today?: {
    date: string;
    sections: number;
    submitted: number;
    locked: number;
    draft: number;
    not_started: number;
    submitted_or_locked: number;
    pending: number;
  };
  attendance_sections?: SectionDay[];
  notices?: { published: number; drafts: number };
  upcoming_events_count?: number;
  // M4 aggregates (admin/principal only, when the backend provides them)
  homework?: {
    draft?: number;
    published?: number;
    archived?: number;
    pending?: number;
    overdue?: number;
  };
  assessments_awaiting_approval?: number;
  assessments_awaiting_publication?: number;
  marks?: {
    draft?: number;
    submitted?: number;
    approved?: number;
    published?: number;
    awaiting_approval?: number;
    awaiting_publish?: number;
  };
  assessments?: {
    draft?: number;
    submitted?: number;
    approved?: number;
    published?: number;
    awaiting_approval?: number;
    awaiting_publish?: number;
  };
  // M5 finance summary (school_admin / principal / accounts only;
  // teacher dashboard carries no fee keys). Amounts are integer paise.
  fees?: FinanceSummary;
}

export type AdminPage =
  | 'dashboard'
  | 'students'
  | 'guardians'
  | 'staff'
  | 'import'
  | 'academics'
  | 'timetable'
  | 'attendance'
  | 'homework'
  | 'marks'
  | 'report-cards'
  | 'fees'
  | 'notices'
  | 'calendar'
  | 'audit';

/* ---------- M4: homework, assessments/marks, report cards, grade bands ----------
 * Normalised shapes produced by the adapter in lib/api.ts (m4Api), which maps
 * the backend payloads onto these fields. Pages only consume these types. */

export type HomeworkStatus = 'draft' | 'published' | 'archived' | string;
export type HomeworkCompletionStatus =
  | 'pending'
  | 'submitted'
  | 'completed'
  | 'returned'
  | 'overdue'
  | string;

export interface HomeworkCounts {
  total: number;
  completed: number;
  submitted: number;
  pending: number;
  overdue: number;
}

export interface Homework {
  id: string;
  title: string;
  description: string | null;
  section_id: string | null;
  section: string | null;
  grade: string | null;
  subject_id: string | null;
  subject: string | null;
  teacher: string | null;
  status: HomeworkStatus;
  due_at: string | null;
  submission_type: string | null;
  attachments_status: string | null;
  is_overdue: boolean;
  counts: HomeworkCounts | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface HomeworkStudentStatus {
  student_id: string;
  display_name: string;
  admission_no: string | null;
  status: HomeworkCompletionStatus;
  submitted_at: string | null;
  is_overdue: boolean;
  feedback: string | null;
}

export interface HomeworkDetail extends Homework {
  students: HomeworkStudentStatus[];
}

export interface HomeworkPayload {
  title: string;
  description?: string;
  section_id: string;
  subject_id: string;
  /** YYYY-MM-DD (backend due_date). */
  due_date: string;
  submission_type?: 'offline' | 'text';
  publish?: boolean;
}

export interface AssessmentType {
  id: string;
  name: string;
  code: string | null;
  is_demo: boolean;
  status: string | null;
}

export type AssessmentStatus = 'draft' | 'submitted' | 'approved' | 'published' | string;

export interface Assessment {
  id: string;
  title: string;
  section_id: string | null;
  section: string | null;
  grade: string | null;
  subject_id: string | null;
  subject: string | null;
  term_id: string | null;
  term: string | null;
  max_marks: number;
  assessment_type_id: string | null;
  assessment_type: string | null;
  return_remarks: string | null;
  publication_version: number | null;
  status: AssessmentStatus;
  assessment_date: string | null;
  entered_count: number | null;
  total_students: number | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface MarkEntry {
  student_id: string;
  display_name: string;
  admission_no: string | null;
  marks_obtained: number | null;
  is_absent: boolean;
  is_exempt: boolean;
  grade: string | null;
  remarks: string | null;
}

export interface AssessmentDetail extends Assessment {
  marks: MarkEntry[];
}

export interface AssessmentPayload {
  title: string;
  section_id: string;
  subject_id: string;
  assessment_type_id: string;
  term_id?: string;
  max_marks: number;
  assessment_date?: string;
}

export interface MarkInput {
  student_id: string;
  marks_obtained: number | null;
  is_absent: boolean;
  is_exempt?: boolean;
}

export interface MarkVersion {
  id: string;
  version: number | string | null;
  status: string | null;
  reason: string | null;
  changed_by: string | null;
  created_at: string | null;
  summary: string | null;
}

export interface ReportCardSubject {
  subject: string;
  assessment: string | null;
  marks_obtained: number | null;
  max_marks: number | null;
  percentage: number | null;
  grade: string | null;
  is_absent: boolean;
  is_exempt: boolean;
  absent_count: number;
  exempt_count: number;
}

export interface ReportCard {
  student_id: string;
  display_name: string;
  admission_no: string | null;
  section: string | null;
  grade: string | null;
  term_id: string | null;
  term: string | null;
  subjects: ReportCardSubject[];
  total_obtained: number | null;
  total_max: number | null;
  percentage: number | null;
  overall_grade: string | null;
  attendance_percentage: number | null;
  attendance_present: number | null;
  attendance_total: number | null;
  remarks: string | null;
  generated_at: string | null;
  grade_bands_are_demo: boolean;
  grade_bands_note: string | null;
  rank_status: string | null;
  published_assessments: number | null;
}

export interface GradeBand {
  id: string | null;
  grade: string;
  min_percentage: number;
  max_percentage: number;
  remark: string | null;
  is_demo: boolean;
  status: string | null;
}

/* ---------- M5: fees, invoices, payments, receipts ----------
 * Shapes per docs/M5_API_CONTRACT.md. Every amount is integer paise (INR);
 * the UI formats ₹ for display and converts rupee input back to paise.
 * Online payment is a disabled, labelled adapter — no checkout exists. */

export interface OnlinePaymentState {
  enabled: boolean;
  status: string;
  label: string;
  message?: string | null;
  checkout_url: string | null;
  provider: string | null;
}

export interface FeeHead {
  id: string;
  name: string;
  code: string;
  description: string | null;
  is_demo: boolean;
  status: 'active' | 'inactive' | string;
}

export interface FeeStructureItem {
  id: string;
  fee_head_id: string;
  fee_head: string | null;
  fee_head_code: string | null;
  amount_paise: number;
  sort_order: number;
}

export interface FeeStructure {
  id: string;
  grade_id: string;
  grade: string | null;
  term_id: string;
  term: string | null;
  academic_year_id: string | null;
  academic_year: string | null;
  name: string;
  version: number;
  due_date: string;
  items: FeeStructureItem[];
  total_paise: number;
  currency: string;
  late_fee_enabled: boolean;
  late_fee_amount_paise: number;
  late_fee_grace_days: number;
  late_fee_note: string | null;
  is_demo: boolean;
  status: 'active' | 'inactive' | 'superseded' | string;
}

export interface FeeStructurePayload {
  grade_id: string;
  term_id: string;
  name?: string;
  due_date: string;
  items: { fee_head_id: string; amount_paise: number }[];
  late_fee_enabled: boolean;
  late_fee_amount_paise: number;
  late_fee_grace_days: number;
  is_demo?: boolean;
}

export type InvoiceStatus =
  | 'unpaid'
  | 'partially_paid'
  | 'paid'
  | 'waived'
  | 'cancelled'
  | string;

export interface InvoiceLine {
  id: string;
  kind: 'fee' | 'concession' | string;
  label: string;
  fee_head_id: string | null;
  concession_id: string | null;
  amount_paise: number;
  sort_order: number;
}

export type PaymentMode = 'cash' | 'cheque' | 'upi_office' | 'bank_transfer' | 'online';
export type PaymentStatus = 'pending' | 'recorded' | 'reversed' | 'failed' | string;

export interface FeePayment {
  id: string;
  invoice_id: string;
  student_id: string;
  amount_paise: number;
  currency: string;
  channel: 'manual' | 'online' | string;
  mode: PaymentMode | string;
  reference: string | null;
  idempotency_key: string | null;
  status: PaymentStatus;
  paid_on: string | null;
  recorded_by_user_id: string | null;
  recorded_by: string | null;
  provider: string | null;
  provider_transaction_id: string | null;
  receipt_id: string | null;
  receipt_number: string | null;
  reversed_at: string | null;
  reversal_reason: string | null;
  created_at?: string | null;
}

export interface FeeInvoice {
  id: string;
  invoice_number: string;
  student_id: string;
  display_name: string;
  admission_no: string;
  section: string | null;
  grade: string | null;
  term_id: string;
  term: string | null;
  academic_year: string | null;
  fee_structure_id: string;
  structure_version: number;
  currency: string;
  due_date: string;
  status: InvoiceStatus;
  is_overdue: boolean;
  subtotal_paise: number;
  concession_paise: number;
  late_fee_paise: number;
  late_fee_enabled: boolean;
  total_paise: number;
  paid_paise: number;
  waived_paise: number;
  balance_paise: number;
  is_demo: boolean;
  waive_reason: string | null;
  cancel_reason: string | null;
  online_payment: OnlinePaymentState;
  can_pay?: boolean;
  read_only?: boolean;
  /** Detail responses only. */
  lines?: InvoiceLine[];
  payments?: FeePayment[];
}

export interface GenerateResult {
  created_count: number;
  existing_count: number;
  skipped: { student_id: string; reason: string }[];
  invoices: FeeInvoice[];
}

export interface FeeConcession {
  id: string;
  student_id: string;
  term_id: string | null;
  fee_head_id: string | null;
  fee_head: string | null;
  concession_type: 'fixed' | 'percentage' | string;
  amount_paise: number;
  percent_bps: number;
  applied_amount_paise: number;
  reason: string;
  status: 'active' | 'applied' | 'revoked' | string;
  applied_invoice_id: string | null;
  revoked_at: string | null;
  revoke_reason: string | null;
  created_at?: string | null;
}

export interface Receipt {
  id: string;
  receipt_number: string;
  sequence: number;
  payment_id: string;
  invoice_id: string;
  invoice_number: string;
  student_id: string;
  display_name: string;
  admission_no: string;
  academic_year: string | null;
  amount_paise: number;
  currency: string;
  mode: PaymentMode | string;
  reference: string | null;
  channel: string | null;
  payment_status: PaymentStatus | null;
  is_void: boolean;
  paid_on: string | null;
  invoice_status: InvoiceStatus | null;
  invoice_balance_paise: number | null;
  issued_at: string | null;
  is_demo: boolean;
}

export interface RecordPaymentResult extends FeePayment {
  invoice: FeeInvoice;
  idempotent_replay: boolean;
}

export interface FinanceSummary {
  currency: string;
  collections_today_paise: number;
  collections_today_count: number;
  outstanding_total_paise: number;
  open_invoices: number;
  overdue_count: number;
  invoices_by_status: Record<string, number>;
  online_payment: OnlinePaymentState;
}

export interface StudentFees {
  student_id: string;
  admission_no: string;
  can_pay: boolean;
  read_only: boolean;
  summary: {
    currency: string;
    outstanding_paise: number;
    open_invoices: number;
    overdue_count: number;
    next_due_date: string | null;
    next_due_amount_paise: number | null;
    next_due_invoice_id: string | null;
    online_payment: OnlinePaymentState;
  };
  invoices: FeeInvoice[];
  payments: FeePayment[];
  online_payment: OnlinePaymentState;
}

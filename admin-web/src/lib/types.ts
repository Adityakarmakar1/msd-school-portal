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
  | 'notices'
  | 'calendar'
  | 'audit';

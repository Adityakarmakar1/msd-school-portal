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

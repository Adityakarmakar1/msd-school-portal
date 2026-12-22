// API client for the M2 contract (docs/M2_API_CONTRACT.md).
// Base URL from VITE_API_URL (default http://localhost:8000); every call goes
// to `${VITE_API_URL}/v1/...` with the in-memory Bearer token.
// A 401 clears the session and sends the user back to the login screen.

const RAW_BASE = (import.meta.env.VITE_API_URL as string | undefined) || 'http://localhost:8000';
export const API_BASE = RAW_BASE.replace(/\/+$/, '');

export const TOKEN_KEY = 'msd_access_token';
export const REFRESH_KEY = 'msd_refresh_token';
export const USER_KEY = 'msd_user';

/** In-memory access token — intentionally never written to web storage. */
let accessToken: string | null = null;

export function setAccessToken(token: string | null) {
  accessToken = token;
}

export function getToken(): string | null {
  return accessToken;
}

function sessionGet(key: string): string | null {
  try {
    return sessionStorage.getItem(key);
  } catch {
    return null; // storage unavailable (e.g. blocked cookies/storage)
  }
}

function sessionSet(key: string, value: string) {
  try {
    sessionStorage.setItem(key, value);
  } catch {
    /* in-memory access token still works for this page load */
  }
}

function sessionRemove(key: string) {
  try {
    sessionStorage.removeItem(key);
  } catch {
    /* ignore */
  }
}

/** Remove pre-M6 localStorage session copies so old tokens do not linger. */
export function purgeLegacyLocalSession() {
  try {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(REFRESH_KEY);
    localStorage.removeItem(USER_KEY);
  } catch {
    /* ignore */
  }
}

export function getRefreshToken(): string | null {
  return sessionGet(REFRESH_KEY);
}

export function setRefreshToken(token: string | null) {
  if (token) sessionSet(REFRESH_KEY, token);
  else sessionRemove(REFRESH_KEY);
}

export function getStoredUserJson(): string | null {
  return sessionGet(USER_KEY);
}

export function setStoredUserJson(json: string | null) {
  if (json) sessionSet(USER_KEY, json);
  else sessionRemove(USER_KEY);
}

type UnauthorizedHandler = () => void;
let onUnauthorized: UnauthorizedHandler | null = null;

export function setUnauthorizedHandler(handler: UnauthorizedHandler | null) {
  onUnauthorized = handler;
}

export function clearSession() {
  accessToken = null;
  sessionRemove(TOKEN_KEY); // never written, removed defensively
  sessionRemove(REFRESH_KEY);
  sessionRemove(USER_KEY);
  purgeLegacyLocalSession();
}

export class ApiError extends Error {
  status: number;
  code: string;
  fieldErrors: Record<string, string>;
  /** Backend correlation id from the error envelope, when provided. */
  requestId: string | null;
  /** Seconds to wait before retrying (429 Retry-After), when provided. */
  retryAfterSeconds: number | null;

  constructor(
    status: number,
    code: string,
    message: string,
    fieldErrors: Record<string, string> = {},
    requestId: string | null = null,
    retryAfterSeconds: number | null = null,
  ) {
    super(message);
    this.status = status;
    this.code = code;
    this.fieldErrors = fieldErrors;
    this.requestId = requestId;
    this.retryAfterSeconds = retryAfterSeconds;
  }
}

/** Parse a Retry-After header (delta-seconds or HTTP-date) into seconds. */
function parseRetryAfter(res: Response): number | null {
  const raw = res.headers.get('Retry-After');
  if (!raw) return null;
  const seconds = Number(raw);
  if (Number.isFinite(seconds) && seconds >= 0) return Math.ceil(seconds);
  const at = Date.parse(raw);
  if (!Number.isNaN(at)) return Math.max(0, Math.ceil((at - Date.now()) / 1000));
  return null;
}

interface ErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    field_errors?: Record<string, string>;
    request_id?: string;
    retryable?: boolean;
  };
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers['Content-Type'] = 'application/json';

  let res: Response;
  try {
    res = await fetch(`${API_BASE}/v1${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(
      0,
      'network_error',
      `Could not reach the backend at ${API_BASE}. Is it running? Check VITE_API_URL.`,
    );
  }

  if (res.status === 401) {
    // Session expired / invalid: clear and return to login with a message.
    // The auth endpoints are excluded: a failed login/refresh/logout must
    // not be reported as "session expired" (login shows its own generic
    // error; boot refresh and logout handle their own outcomes). After the
    // first clear there is no token, so repeat 401s cannot loop.
    const isAuthEndpoint = path.startsWith('/auth/');
    const hadToken = Boolean(token);
    if (!isAuthEndpoint) {
      clearSession();
      if (hadToken && onUnauthorized) onUnauthorized();
    }
  }

  if (res.status === 204) return undefined as T;

  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }

  if (!res.ok) {
    const env = (data ?? {}) as ErrorEnvelope;
    const retryAfterSeconds = res.status === 429 ? parseRetryAfter(res) : null;
    const message =
      res.status === 429
        ? // Generic rate-limit wording: never reveals whether the account
          // exists or which limit was hit.
          retryAfterSeconds !== null && retryAfterSeconds > 0
            ? `Too many attempts. Please wait about ${retryAfterSeconds} second${retryAfterSeconds === 1 ? '' : 's'} and try again.`
            : 'Too many attempts. Please wait a minute and try again.'
        : env.error?.message ||
          (res.status === 401
            ? 'Invalid identifier or password.'
            : res.status === 403
              ? 'You do not have permission to do this with your current role.'
              : res.status === 409
                ? 'This conflicts with existing data.'
                : `Request failed (${res.status}).`);
    throw new ApiError(
      res.status,
      env.error?.code || 'error',
      message,
      env.error?.field_errors || {},
      env.error?.request_id || null,
      retryAfterSeconds,
    );
  }

  return data as T;
}

export const api = {
  get: <T>(path: string) => request<T>('GET', path),
  post: <T>(path: string, body?: unknown) => request<T>('POST', path, body ?? {}),
  patch: <T>(path: string, body: unknown) => request<T>('PATCH', path, body),
  put: <T>(path: string, body: unknown) => request<T>('PUT', path, body),
  delete: <T>(path: string) => request<T>('DELETE', path),
};

export function qs(params: Record<string, string | undefined>): string {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== '') sp.set(k, v);
  }
  const s = sp.toString();
  return s ? `?${s}` : '';
}

/* ---------- M3 API (attendance / notices / calendar / dashboard) ---------- */

import type {
  AttendanceOverview,
  AttendanceSession,
  AttendanceStatus,
  CalendarEvent,
  CalendarEventPayload,
  Notice,
  NoticePayload,
  RoleDashboard,
} from './types';

export const m3Api = {
  dashboard: () => api.get<RoleDashboard>('/dashboard'),

  attendanceOverview: (date: string) =>
    api.get<AttendanceOverview>(`/admin/attendance/overview${qs({ date })}`),
  attendanceSession: (id: string) =>
    api.get<AttendanceSession>(`/attendance/sessions/${id}`),
  lockSession: (id: string) =>
    api.post<AttendanceSession>(`/attendance/sessions/${id}/lock`),
  unlockSession: (id: string, reason: string) =>
    api.post<AttendanceSession>(`/attendance/sessions/${id}/unlock`, { reason }),
  correctSession: (
    id: string,
    reason: string,
    marks: { student_id: string; status: AttendanceStatus; note?: string }[],
  ) =>
    api.post<AttendanceSession>(`/attendance/sessions/${id}/corrections`, {
      reason,
      marks,
    }),

  /** Admin/principal: all notices incl. drafts/scheduled/expired. */
  adminNotices: (status?: string) =>
    api.get<{ notices: Notice[] }>(`/admin/notices${qs({ status })}`),
  /** Caller's audience-visible inbox (used for the accounts role). */
  noticeInbox: () =>
    api.get<{ notices: Notice[]; unread_count: number }>('/notices'),
  createNotice: (payload: NoticePayload) => api.post<Notice>('/notices', payload),
  updateNotice: (id: string, payload: Partial<NoticePayload>) =>
    api.patch<Notice>(`/notices/${id}`, payload),
  deleteNotice: (id: string) => api.delete<void>(`/notices/${id}`),
  publishNotice: (id: string) => api.post<Notice>(`/notices/${id}/publish`),

  /** Admin/principal: all events incl. drafts. */
  adminCalendarEvents: (from: string, to: string) =>
    api.get<{ events: CalendarEvent[]; from: string; to: string }>(
      `/admin/calendar/events${qs({ from, to })}`,
    ),
  /** Audience-scoped published events (used for the accounts role). */
  calendarEvents: (from: string, to: string) =>
    api.get<{ events: CalendarEvent[]; from: string; to: string }>(
      `/calendar/events${qs({ from, to })}`,
    ),
  createCalendarEvent: (payload: CalendarEventPayload) =>
    api.post<CalendarEvent>('/calendar/events', payload),
  updateCalendarEvent: (id: string, payload: Partial<CalendarEventPayload>) =>
    api.patch<CalendarEvent>(`/calendar/events/${id}`, payload),
  deleteCalendarEvent: (id: string) => api.delete<void>(`/calendar/events/${id}`),
};

/** Today in the school timezone (Asia/Kolkata), as YYYY-MM-DD. */
export function todayKolkata(): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date());
}

/** Format an ISO datetime for display in the school timezone. */
export function fmtDateTimeKolkata(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('en-IN', {
    timeZone: 'Asia/Kolkata',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

export function fmtDateKolkata(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString('en-IN', {
    timeZone: 'Asia/Kolkata',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
}

/* ---------- M4 API (homework / assessments+marks / report cards) ----------
 * Endpoints per backend modules homework.py + assessments.py (M4 contract):
 *   GET/POST /homework, GET/PATCH /homework/{id}, POST .../publish|archive
 *   GET/POST /assessments, GET /assessments/{id}, PUT .../marks,
 *   POST .../submit-review|approve|return|publish|corrections,
 *   GET .../versions, GET /assessment-types,
 *   GET /report-cards/students/{id}?term_id=,
 *   GET/POST /admin/grade-bands, PATCH /admin/grade-bands/{id}
 * Accounts is 403 on every academic surface; principal is read-only.
 * Responses are normalised onto lib/types.ts shapes for the pages. */

import type {
  Assessment,
  AssessmentDetail,
  AssessmentPayload,
  AssessmentType,
  GradeBand,
  Homework,
  HomeworkDetail,
  HomeworkPayload,
  MarkEntry,
  MarkInput,
  MarkVersion,
  ReportCard,
} from './types';

type Raw = Record<string, unknown>;

function asRaw(v: unknown): Raw {
  return v && typeof v === 'object' && !Array.isArray(v) ? (v as Raw) : {};
}

function pick(obj: Raw, keys: string[]): unknown {
  for (const k of keys) {
    if (obj[k] !== undefined && obj[k] !== null) return obj[k];
  }
  return null;
}

function str(obj: Raw, keys: string[]): string | null {
  const v = pick(obj, keys);
  return v === null ? null : String(v);
}

function num(obj: Raw, keys: string[]): number | null {
  const v = pick(obj, keys);
  if (v === null) return null;
  const n = typeof v === 'number' ? v : Number(v);
  return Number.isFinite(n) ? n : null;
}

function bool(obj: Raw, keys: string[]): boolean {
  const v = pick(obj, keys);
  return v === true || v === 'true' || v === 1;
}

function listOf(data: unknown, keys: string[]): Raw[] {
  if (Array.isArray(data)) return data.map(asRaw);
  const obj = asRaw(data);
  for (const k of keys) {
    if (Array.isArray(obj[k])) return (obj[k] as unknown[]).map(asRaw);
  }
  return [];
}

function normalizeHomework(raw: Raw): Homework {
  const completion = asRaw(raw.completion);
  const hasCounts = Object.keys(completion).length > 0;
  return {
    id: str(raw, ['id']) ?? '',
    title: str(raw, ['title']) ?? '(untitled homework)',
    description: str(raw, ['description']),
    section_id: str(raw, ['section_id']),
    section: str(raw, ['section']),
    grade: str(raw, ['grade']),
    subject_id: str(raw, ['subject_id']),
    subject: str(raw, ['subject']),
    teacher: str(raw, ['teacher']),
    status: str(raw, ['status']) ?? 'draft',
    due_at: str(raw, ['due_date']),
    submission_type: str(raw, ['submission_type']),
    attachments_status: str(raw, ['attachments_status']),
    is_overdue: bool(raw, ['is_overdue']),
    counts: hasCounts
      ? {
          total: num(completion, ['total']) ?? 0,
          completed: num(completion, ['done', 'completed']) ?? 0,
          submitted: 0,
          pending: num(completion, ['pending']) ?? 0,
          overdue: num(completion, ['overdue']) ?? 0,
        }
      : null,
    created_at: str(raw, ['created_at']),
    updated_at: str(raw, ['updated_at']),
  };
}

function normalizeHomeworkDetail(raw: Raw): HomeworkDetail {
  const base = normalizeHomework(raw);
  const students = listOf(raw, ['students']).map((s) => {
    const status = str(s, ['status']) ?? 'pending';
    return {
      student_id: str(s, ['student_id']) ?? '',
      display_name: str(s, ['display_name']) ?? '—',
      admission_no: str(s, ['admission_no']),
      status,
      submitted_at: str(s, ['submitted_at', 'done_at']),
      is_overdue: bool(s, ['is_overdue']),
      feedback: null,
    };
  });
  return { ...base, students };
}

function normalizeMark(raw: Raw): MarkEntry {
  const state = (str(raw, ['state']) ?? '').toLowerCase();
  return {
    student_id: str(raw, ['student_id']) ?? '',
    display_name: str(raw, ['display_name']) ?? '—',
    admission_no: str(raw, ['admission_no']),
    marks_obtained: num(raw, ['marks_obtained']),
    is_absent: bool(raw, ['absent']) || state === 'absent',
    is_exempt: bool(raw, ['exempt']) || state === 'exempt',
    grade: str(raw, ['grade']),
    remarks: null,
  };
}

function normalizeAssessment(raw: Raw): Assessment {
  const term = asRaw(raw.term);
  const summary = asRaw(raw.entry_summary);
  return {
    id: str(raw, ['id']) ?? '',
    title: str(raw, ['title']) ?? '(untitled assessment)',
    section_id: str(raw, ['section_id']),
    section: str(raw, ['section']),
    grade: str(raw, ['grade']),
    subject_id: str(raw, ['subject_id']),
    subject: str(raw, ['subject']),
    term_id: str(raw, ['term_id']) ?? str(term, ['id']),
    term: str(term, ['name']),
    assessment_type_id: str(raw, ['assessment_type_id']),
    assessment_type: str(raw, ['assessment_type']),
    return_remarks: str(raw, ['return_remarks']),
    publication_version: num(raw, ['publication_version']),
    max_marks: num(raw, ['max_marks']) ?? 0,
    status: str(raw, ['status']) ?? 'draft',
    assessment_date: str(raw, ['assessment_date']),
    entered_count: num(summary, ['entered']),
    total_students: num(summary, ['total_students']),
    created_at: str(raw, ['created_at']),
    updated_at: str(raw, ['updated_at']),
  };
}

function normalizeAssessmentDetail(raw: Raw): AssessmentDetail {
  const base = normalizeAssessment(raw);
  const marks = listOf(raw, ['marks']).map(normalizeMark);
  return {
    ...base,
    marks,
    entered_count:
      base.entered_count ??
      marks.filter((m) => m.marks_obtained !== null || m.is_absent || m.is_exempt).length,
    total_students: base.total_students ?? marks.length,
  };
}

function normalizeReportCard(data: unknown): ReportCard {
  const raw = asRaw(data);
  const term = asRaw(raw.term);
  const attendance = asRaw(raw.attendance);
  const present = num(attendance, ['present']);
  const late = num(attendance, ['late']);
  const subjects = listOf(raw, ['subjects']).map((s) => {
    const assessments = listOf(s, ['assessments']);
    const absentCount = num(s, ['absent_count']) ?? 0;
    const exemptCount = num(s, ['exempt_count']) ?? 0;
    const marksObtained = num(s, ['marks_obtained']);
    return {
      subject: str(s, ['subject']) ?? '—',
      assessment:
        assessments.map((a) => str(a, ['title'])).filter(Boolean).join(', ') || null,
      marks_obtained: marksObtained,
      max_marks: num(s, ['max_marks']),
      percentage: num(s, ['percentage']),
      grade: str(s, ['grade']),
      // A subject with no scored assessment is absent/exempt-only; the
      // backend keeps marks null (absent is distinct from zero).
      is_absent: marksObtained === null && absentCount > 0,
      is_exempt: marksObtained === null && absentCount === 0 && exemptCount > 0,
      absent_count: absentCount,
      exempt_count: exemptCount,
    };
  });
  return {
    student_id: str(raw, ['student_id']) ?? '',
    display_name: str(raw, ['display_name']) ?? '—',
    admission_no: str(raw, ['admission_no']),
    section: str(raw, ['section']),
    grade: str(raw, ['grade']),
    term_id: str(term, ['id']),
    term: str(term, ['name']),
    subjects,
    total_obtained: num(raw, ['total_marks_obtained']),
    total_max: num(raw, ['total_max_marks']),
    percentage: num(raw, ['overall_percentage']),
    overall_grade: str(raw, ['overall_grade']),
    attendance_percentage: num(raw, ['attendance_percentage']) ?? num(attendance, ['percentage']),
    attendance_present: present !== null ? present + (late ?? 0) : null,
    attendance_total: num(attendance, ['total', 'denominator']),
    remarks: null,
    generated_at: str(raw, ['generated_at']),
    grade_bands_are_demo: bool(raw, ['grade_bands_are_demo']),
    grade_bands_note: str(raw, ['grade_bands_note']),
    rank_status: str(raw, ['rank_status']),
    published_assessments: num(raw, ['published_assessments']),
  };
}

function normalizeGradeBand(raw: Raw): GradeBand {
  return {
    id: str(raw, ['id']),
    grade: str(raw, ['grade_label', 'grade']) ?? '—',
    min_percentage: num(raw, ['min_percentage']) ?? 0,
    max_percentage: num(raw, ['max_percentage']) ?? 0,
    remark: null,
    is_demo: bool(raw, ['is_demo']),
    status: str(raw, ['status']),
  };
}

function markPayload(marks: MarkInput[]) {
  return {
    marks: marks.map((m) => ({
      student_id: m.student_id,
      // Absent/exempt must carry null marks (backend 422 otherwise).
      marks_obtained: m.is_absent || m.is_exempt ? null : m.marks_obtained,
      absent: m.is_absent,
      exempt: Boolean(m.is_exempt),
    })),
  };
}

export const m4Api = {
  /* Homework */
  homeworkList: async (filters: { section_id?: string; subject_id?: string; status?: string }) => {
    const data = await api.get<unknown>(`/homework${qs(filters)}`);
    return listOf(data, ['homework']).map(normalizeHomework);
  },
  homeworkDetail: async (id: string) =>
    normalizeHomeworkDetail(asRaw(await api.get<unknown>(`/homework/${id}`))),
  createHomework: async (payload: HomeworkPayload) =>
    normalizeHomeworkDetail(asRaw(await api.post<unknown>('/homework', payload))),
  updateHomework: async (
    id: string,
    payload: Partial<Pick<HomeworkPayload, 'title' | 'description' | 'due_date' | 'submission_type'>>,
  ) => normalizeHomeworkDetail(asRaw(await api.patch<unknown>(`/homework/${id}`, payload))),
  publishHomework: async (id: string) =>
    normalizeHomeworkDetail(asRaw(await api.post<unknown>(`/homework/${id}/publish`))),
  archiveHomework: async (id: string) =>
    normalizeHomeworkDetail(asRaw(await api.post<unknown>(`/homework/${id}/archive`))),

  /* Assessments + marks workflow */
  assessmentTypes: async (): Promise<AssessmentType[]> => {
    const data = await api.get<unknown>('/assessment-types');
    return listOf(data, ['assessment_types']).map((t) => ({
      id: str(t, ['id']) ?? '',
      name: str(t, ['name']) ?? '—',
      code: str(t, ['code']),
      is_demo: bool(t, ['is_demo']),
      status: str(t, ['status']),
    }));
  },
  assessmentList: async (filters: { section_id?: string; status?: string; term_id?: string }) => {
    const data = await api.get<unknown>(`/assessments${qs(filters)}`);
    return listOf(data, ['assessments']).map(normalizeAssessment);
  },
  assessmentDetail: async (id: string) =>
    normalizeAssessmentDetail(asRaw(await api.get<unknown>(`/assessments/${id}`))),
  createAssessment: async (payload: AssessmentPayload) =>
    normalizeAssessmentDetail(asRaw(await api.post<unknown>('/assessments', payload))),
  saveMarks: async (id: string, marks: MarkInput[]) =>
    normalizeAssessmentDetail(
      asRaw(await api.put<unknown>(`/assessments/${id}/marks`, markPayload(marks))),
    ),
  submitAssessment: async (id: string) =>
    normalizeAssessmentDetail(
      asRaw(await api.post<unknown>(`/assessments/${id}/submit-review`)),
    ),
  approveAssessment: async (id: string) =>
    normalizeAssessmentDetail(asRaw(await api.post<unknown>(`/assessments/${id}/approve`))),
  returnAssessment: async (id: string, remarks: string) =>
    normalizeAssessmentDetail(
      asRaw(await api.post<unknown>(`/assessments/${id}/return`, { remarks })),
    ),
  publishAssessment: async (id: string) =>
    normalizeAssessmentDetail(asRaw(await api.post<unknown>(`/assessments/${id}/publish`))),
  correctMarks: async (id: string, reason: string, marks: MarkInput[]) =>
    normalizeAssessmentDetail(
      asRaw(
        await api.post<unknown>(`/assessments/${id}/corrections`, {
          reason,
          ...markPayload(marks),
        }),
      ),
    ),
  assessmentVersions: async (id: string): Promise<MarkVersion[]> => {
    const data = await api.get<unknown>(`/assessments/${id}/versions`);
    return listOf(data, ['versions']).map((v) => ({
      id: '',
      version: num(v, ['version']),
      status: bool(v, ['is_correction']) ? 'correction' : 'published',
      reason: str(v, ['correction_reason']),
      changed_by: str(v, ['published_by']),
      created_at: str(v, ['published_at']),
      summary: null,
    }));
  },

  /* Report cards + grade bands */
  reportCard: async (studentId: string, termId?: string) =>
    normalizeReportCard(
      await api.get<unknown>(`/report-cards/students/${studentId}${qs({ term_id: termId })}`),
    ),
  gradeBands: async (): Promise<{ bands: GradeBand[]; areDemo: boolean }> => {
    const data = asRaw(await api.get<unknown>('/admin/grade-bands'));
    return {
      bands: listOf(data, ['grade_bands'])
        .map(normalizeGradeBand)
        .sort((a, b) => b.min_percentage - a.min_percentage),
      areDemo: bool(data, ['grade_bands_are_demo']),
    };
  },
  /** Bands are individual rows: PATCH each changed band (admin only). */
  updateGradeBands: async (bands: GradeBand[]): Promise<void> => {
    for (const b of bands) {
      if (!b.id) continue;
      await api.patch(`/admin/grade-bands/${b.id}`, {
        grade_label: b.grade,
        min_percentage: b.min_percentage,
        max_percentage: b.max_percentage,
      });
    }
  },
};

/* ---------- M5 API (fees / invoices / payments / receipts) ----------
 * Endpoints per docs/M5_API_CONTRACT.md. Amounts are integer paise.
 * Finance write roles: school_admin + accounts. Principal reads (writes
 * 403); teacher/student/guardian have no admin-console fee access. */

import type {
  FeeConcession,
  FeeHead,
  FeeInvoice,
  FeePayment,
  FeeStructure,
  FeeStructurePayload,
  FinanceSummary,
  GenerateResult,
  OnlinePaymentState,
  Receipt,
  RecordPaymentResult,
  StudentFees,
} from './types';

/** Format integer paise as ₹ with Indian (lakh) grouping, e.g. ₹1,60,000.50.
 *  Paise are shown only when non-zero so whole rupees stay clean. */
export function fmtINR(paise: number | null | undefined): string {
  if (paise === null || paise === undefined || !Number.isFinite(paise)) return '—';
  const negative = paise < 0;
  const abs = Math.abs(Math.round(paise));
  const rupees = Math.floor(abs / 100);
  const rem = abs % 100;
  const grouped = rupees.toLocaleString('en-IN');
  const body = rem === 0 ? grouped : `${grouped}.${String(rem).padStart(2, '0')}`;
  return `${negative ? '−' : ''}₹${body}`;
}

/** Parse a rupee input string into integer paise. Returns null when the
 *  input is not a valid non-negative amount with at most 2 decimal places.
 *  String-based parsing avoids float rounding (e.g. 0.1 + 0.2 traps). */
export function parseRupeesToPaise(input: string): number | null {
  const cleaned = input.trim().replace(/[₹,\s]/g, '');
  if (!/^\d+(\.\d{1,2})?$/.test(cleaned)) return null;
  const [whole, frac = ''] = cleaned.split('.');
  const paise = Number(whole) * 100 + Number(frac.padEnd(2, '0'));
  return Number.isSafeInteger(paise) ? paise : null;
}

/** Paise → plain rupee string for form inputs (no grouping/symbol). */
export function paiseToRupeeInput(paise: number): string {
  const rupees = Math.floor(Math.abs(paise) / 100);
  const rem = Math.abs(paise) % 100;
  const body = rem === 0 ? String(rupees) : `${rupees}.${String(rem).padStart(2, '0')}`;
  return paise < 0 ? `-${body}` : body;
}

export const m5Api = {
  summary: () => api.get<FinanceSummary>('/finance/summary'),
  onlinePaymentStatus: () => api.get<OnlinePaymentState>('/finance/online-payment/status'),

  feeHeads: async (): Promise<FeeHead[]> =>
    (await api.get<{ fee_heads: FeeHead[] }>('/finance/fee-heads')).fee_heads ?? [],
  createFeeHead: (payload: { name: string; code: string; description?: string }) =>
    api.post<FeeHead>('/finance/fee-heads', payload),
  updateFeeHead: (id: string, payload: { name?: string; description?: string; status?: string }) =>
    api.patch<FeeHead>(`/finance/fee-heads/${id}`, payload),
  deactivateFeeHead: (id: string) => api.delete<FeeHead>(`/finance/fee-heads/${id}`),

  structures: async (filters: { grade_id?: string; term_id?: string; status?: string }) =>
    (
      await api.get<{ fee_structures: FeeStructure[] }>(
        `/finance/fee-structures${qs(filters)}`,
      )
    ).fee_structures ?? [],
  createStructure: (payload: FeeStructurePayload) =>
    api.post<FeeStructure>('/finance/fee-structures', payload),
  /** Full edit only while no invoices exist; afterwards the API returns 409
   *  for amount/date/late-fee changes (create a new version instead). */
  updateStructure: (id: string, payload: Partial<FeeStructurePayload> & { status?: string }) =>
    api.patch<FeeStructure>(`/finance/fee-structures/${id}`, payload),
  deactivateStructure: (id: string) =>
    api.delete<FeeStructure>(`/finance/fee-structures/${id}`),

  invoices: async (filters: {
    student_id?: string;
    term_id?: string;
    status?: string;
    section_id?: string;
    grade_id?: string;
  }) =>
    (await api.get<{ invoices: FeeInvoice[] }>(`/finance/invoices${qs(filters)}`)).invoices ??
    [],
  invoice: (id: string) => api.get<FeeInvoice>(`/finance/invoices/${id}`),
  generateInvoices: (payload: {
    term_id: string;
    student_id?: string;
    section_id?: string;
    grade_id?: string;
    fee_structure_id?: string;
    due_date?: string;
    allow_additional?: boolean;
  }) => api.post<GenerateResult>('/finance/invoices/generate', payload),
  waiveInvoice: (id: string, reason: string) =>
    api.post<FeeInvoice>(`/finance/invoices/${id}/waive`, { reason }),
  cancelInvoice: (id: string, reason: string) =>
    api.post<FeeInvoice>(`/finance/invoices/${id}/cancel`, { reason }),

  concessions: async (filters: { student_id?: string; status?: string }) =>
    (
      await api.get<{ concessions: FeeConcession[] }>(`/finance/concessions${qs(filters)}`)
    ).concessions ?? [],
  createConcession: (payload: {
    student_id: string;
    term_id?: string;
    fee_head_id?: string;
    concession_type: 'fixed' | 'percentage';
    amount_paise?: number;
    percent_bps?: number;
    reason: string;
  }) => api.post<FeeConcession>('/finance/concessions', payload),
  revokeConcession: (id: string, reason: string) =>
    api.post<FeeConcession>(`/finance/concessions/${id}/revoke`, { reason }),

  recordPayment: (payload: {
    invoice_id: string;
    amount_paise: number;
    mode: 'cash' | 'cheque' | 'upi_office' | 'bank_transfer';
    reference?: string;
    idempotency_key: string;
    paid_on?: string;
  }) => api.post<RecordPaymentResult>('/finance/payments', payload),
  payments: async (filters: { invoice_id?: string; student_id?: string; status?: string }) =>
    (await api.get<{ payments: FeePayment[] }>(`/finance/payments${qs(filters)}`)).payments ??
    [],
  reversePayment: (id: string, reason: string) =>
    api.post<FeePayment>(`/finance/payments/${id}/reverse`, { reason }),
  receipt: (id: string) => api.get<Receipt>(`/receipts/${id}`),

  studentFees: (studentId: string) => api.get<StudentFees>(`/fees/students/${studentId}`),
};

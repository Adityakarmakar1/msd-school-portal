// API client for the M2 contract (docs/M2_API_CONTRACT.md).
// Base URL from VITE_API_URL (default http://localhost:8000); every call goes
// to `${VITE_API_URL}/v1/...` with a Bearer token from localStorage.
// A 401 clears the session and sends the user back to the login screen.

const RAW_BASE = (import.meta.env.VITE_API_URL as string | undefined) || 'http://localhost:8000';
export const API_BASE = RAW_BASE.replace(/\/+$/, '');

export const TOKEN_KEY = 'msd_access_token';
export const REFRESH_KEY = 'msd_refresh_token';
export const USER_KEY = 'msd_user';

type UnauthorizedHandler = () => void;
let onUnauthorized: UnauthorizedHandler | null = null;

export function setUnauthorizedHandler(handler: UnauthorizedHandler | null) {
  onUnauthorized = handler;
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(USER_KEY);
}

export class ApiError extends Error {
  status: number;
  code: string;
  fieldErrors: Record<string, string>;

  constructor(status: number, code: string, message: string, fieldErrors: Record<string, string> = {}) {
    super(message);
    this.status = status;
    this.code = code;
    this.fieldErrors = fieldErrors;
  }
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
    // Session expired / invalid: back to login. Login itself also returns a
    // generic 401 — the caller shows that message; clearing is harmless there.
    const hadToken = Boolean(token);
    clearSession();
    if (hadToken && onUnauthorized) onUnauthorized();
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
    const message =
      env.error?.message ||
      (res.status === 401
        ? 'Invalid identifier or password.'
        : res.status === 403
          ? 'You do not have permission to do this with your current role.'
          : res.status === 409
            ? 'This conflicts with existing data.'
            : res.status === 429
              ? 'Too many attempts. Please wait a moment and try again.'
              : `Request failed (${res.status}).`);
    throw new ApiError(res.status, env.error?.code || 'error', message, env.error?.field_errors || {});
  }

  return data as T;
}

export const api = {
  get: <T>(path: string) => request<T>('GET', path),
  post: <T>(path: string, body?: unknown) => request<T>('POST', path, body ?? {}),
  patch: <T>(path: string, body: unknown) => request<T>('PATCH', path, body),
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

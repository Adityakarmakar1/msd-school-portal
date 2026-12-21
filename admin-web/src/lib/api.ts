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

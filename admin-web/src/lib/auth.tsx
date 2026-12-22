import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import {
  ApiError,
  api,
  clearSession,
  getRefreshToken,
  getStoredUserJson,
  purgeLegacyLocalSession,
  setAccessToken,
  setRefreshToken,
  setStoredUserJson,
  setUnauthorizedHandler,
} from './api';
import type { LoginResponse, Role, User } from './types';

export const ADMIN_ROLES: Role[] = ['school_admin', 'principal', 'accounts'];

interface AuthState {
  user: User | null;
  /** True while a stored session is being restored via silent refresh. */
  restoring: boolean;
  /** Shown on the login screen after expiry / failed restore; null otherwise. */
  sessionMessage: string | null;
  /** True when the active role may use the admin console at all. */
  isAdminRole: boolean;
  /** Only school_admin may write general admin data; principal/accounts
   *  are read-only there. */
  canWrite: boolean;
  /** M5 finance operator: school_admin + accounts may write fees;
   *  principal reads finance only (writes 403). */
  canWriteFinance: boolean;
  login: (identifier: string, password: string) => Promise<User>;
  logout: () => Promise<void>;
  switchRole: (role: Role) => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

function readStoredUser(): User | null {
  try {
    const raw = getStoredUserJson();
    // The access token is memory-only, so a reload has no token yet: the
    // session is restorable iff a refresh token + profile are stored.
    if (!raw || !getRefreshToken()) return null;
    return JSON.parse(raw) as User;
  } catch {
    return null;
  }
}

function storeUser(user: User) {
  setStoredUserJson(JSON.stringify(user));
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(() => readStoredUser());
  const [restoring, setRestoring] = useState<boolean>(() => readStoredUser() !== null);
  const [sessionMessage, setSessionMessage] = useState<string | null>(null);
  const restoreStarted = useRef(false);

  // Any 401 from the API client (auth endpoints excluded there) drops us
  // back to the login screen with an explanation. The client clears the
  // session before calling this, and only calls it when a token was sent,
  // so this cannot loop.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser(null);
      setRestoring(false);
      setSessionMessage('Your session has expired. Please sign in again.');
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  // Restore a stored session after a reload: the access token is
  // memory-only, so exchange the sessionStorage refresh token for a fresh
  // (rotated) pair, then refresh the profile from GET /me. A failed restore
  // clears everything and lands on login with a message — never a
  // half-signed-in console with no usable token.
  useEffect(() => {
    purgeLegacyLocalSession();
    if (restoreStarted.current) return; // StrictMode double-invoke guard:
    restoreStarted.current = true; // refresh tokens rotate, so run once.
    const refresh = getRefreshToken();
    if (!refresh || !readStoredUser()) {
      if (refresh || getStoredUserJson()) clearSession(); // incomplete pair
      setRestoring(false);
      return;
    }
    let cancelled = false;
    api
      .post<LoginResponse>('/auth/refresh', { refresh_token: refresh })
      .then(async (res) => {
        setAccessToken(res.access_token);
        setRefreshToken(res.refresh_token ?? null);
        if (res.user) {
          storeUser(res.user);
          if (!cancelled) setUser(res.user);
        }
        try {
          const data = await api.get<Record<string, unknown>>('/me');
          const raw = (data.user as Record<string, unknown> | undefined) ?? data;
          if (!cancelled && raw && typeof raw === 'object' && 'id' in raw && 'roles' in raw) {
            const fresh = raw as unknown as User;
            storeUser(fresh);
            setUser(fresh);
          }
        } catch {
          /* profile refresh is best-effort; the refreshed session stands */
        }
      })
      .catch((err: unknown) => {
        clearSession();
        if (cancelled) return;
        setUser(null);
        setSessionMessage(
          err instanceof ApiError && err.status === 401
            ? 'Your session has expired. Please sign in again.'
            : 'We could not restore your session. Please sign in again.',
        );
      })
      .finally(() => {
        if (!cancelled) setRestoring(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const login = useCallback(async (identifier: string, password: string) => {
    const res = await api.post<LoginResponse>('/auth/login', { identifier, password });
    purgeLegacyLocalSession();
    setAccessToken(res.access_token); // memory only — never persisted
    setRefreshToken(res.refresh_token ?? null); // sessionStorage (tab-scoped)
    storeUser(res.user);
    setSessionMessage(null);
    setUser(res.user);
    return res.user;
  }, []);

  const logout = useCallback(async () => {
    const refresh = getRefreshToken();
    try {
      if (refresh) await api.post('/auth/logout', { refresh_token: refresh });
    } catch {
      /* best effort — clear locally regardless */
    }
    clearSession();
    setSessionMessage(null); // deliberate sign-out: no expiry message
    setUser(null);
  }, []);

  const switchRole = useCallback(
    async (role: Role) => {
      const res = await api.post<{ access_token: string; active_role: Role; roles: Role[] }>(
        '/auth/switch-role',
        { role },
      );
      setAccessToken(res.access_token); // memory only
      setUser((prev) => {
        if (!prev) return prev;
        const next: User = {
          ...prev,
          active_role: res.active_role,
          roles: res.roles?.length ? res.roles : prev.roles,
        };
        storeUser(next);
        return next;
      });
    },
    [],
  );

  const value = useMemo<AuthState>(
    () => ({
      user,
      restoring,
      sessionMessage,
      isAdminRole: Boolean(user && ADMIN_ROLES.includes(user.active_role)),
      canWrite: user?.active_role === 'school_admin',
      canWriteFinance:
        user?.active_role === 'school_admin' || user?.active_role === 'accounts',
      login,
      logout,
      switchRole,
    }),
    [user, restoring, sessionMessage, login, logout, switchRole],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>');
  return ctx;
}

export function roleLabel(role: string): string {
  return role.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

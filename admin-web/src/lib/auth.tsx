import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import {
  api,
  clearSession,
  getToken,
  REFRESH_KEY,
  setUnauthorizedHandler,
  TOKEN_KEY,
  USER_KEY,
} from './api';
import type { LoginResponse, Role, User } from './types';

export const ADMIN_ROLES: Role[] = ['school_admin', 'principal', 'accounts'];

interface AuthState {
  user: User | null;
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
    const raw = localStorage.getItem(USER_KEY);
    if (!raw || !getToken()) return null;
    return JSON.parse(raw) as User;
  } catch {
    return null;
  }
}

function storeUser(user: User) {
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(() => readStoredUser());

  // Any 401 from the API client drops us back to the login screen.
  useEffect(() => {
    setUnauthorizedHandler(() => setUser(null));
    return () => setUnauthorizedHandler(null);
  }, []);

  // Refresh the stored profile from GET /me on load. Network errors keep the
  // stored user (backend may simply be down); a 401 is handled above.
  useEffect(() => {
    if (!getToken()) return;
    let cancelled = false;
    api
      .get<Record<string, unknown>>('/me')
      .then((data) => {
        if (cancelled) return;
        const raw = (data.user as Record<string, unknown> | undefined) ?? data;
        if (raw && typeof raw === 'object' && 'id' in raw && 'roles' in raw) {
          const fresh = raw as unknown as User;
          storeUser(fresh);
          setUser(fresh);
        }
      })
      .catch(() => {
        /* keep stored user */
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const login = useCallback(async (identifier: string, password: string) => {
    const res = await api.post<LoginResponse>('/auth/login', { identifier, password });
    localStorage.setItem(TOKEN_KEY, res.access_token);
    if (res.refresh_token) localStorage.setItem(REFRESH_KEY, res.refresh_token);
    storeUser(res.user);
    setUser(res.user);
    return res.user;
  }, []);

  const logout = useCallback(async () => {
    const refresh = localStorage.getItem(REFRESH_KEY);
    try {
      if (refresh) await api.post('/auth/logout', { refresh_token: refresh });
    } catch {
      /* best effort — clear locally regardless */
    }
    clearSession();
    setUser(null);
  }, []);

  const switchRole = useCallback(
    async (role: Role) => {
      const res = await api.post<{ access_token: string; active_role: Role; roles: Role[] }>(
        '/auth/switch-role',
        { role },
      );
      localStorage.setItem(TOKEN_KEY, res.access_token);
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
      isAdminRole: Boolean(user && ADMIN_ROLES.includes(user.active_role)),
      canWrite: user?.active_role === 'school_admin',
      canWriteFinance:
        user?.active_role === 'school_admin' || user?.active_role === 'accounts',
      login,
      logout,
      switchRole,
    }),
    [user, login, logout, switchRole],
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

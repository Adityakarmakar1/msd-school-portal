import { useEffect, useState, type FormEvent } from 'react';
import { API_BASE, ApiError } from '../lib/api';
import { useAuth } from '../lib/auth';
import { Button, ErrorBanner, Field, Input, LogoTile } from '../components/ui';

const DEMO_ACCOUNTS: { identifier: string; role: string }[] = [
  { identifier: 'admin@demo.msd', role: 'School Admin (full access)' },
  { identifier: 'principal@demo.msd', role: 'Principal (read-only + audit)' },
  { identifier: 'accounts@demo.msd', role: 'Accounts (fees & collections)' },
  { identifier: 'teacher@demo.msd', role: 'Teacher — no admin console' },
  { identifier: 'guardian@demo.msd', role: 'Guardian — no admin console' },
  { identifier: 'student@demo.msd', role: 'Student — no admin console' },
];

export function LoginPage() {
  const { login, sessionMessage } = useAuth();
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  // Seconds left in a server-imposed rate-limit wait (429 + Retry-After).
  const [retryIn, setRetryIn] = useState(0);

  useEffect(() => {
    if (retryIn <= 0) return;
    const t = setTimeout(() => setRetryIn((n) => Math.max(0, n - 1)), 1000);
    return () => clearTimeout(t);
  }, [retryIn]);

  const rateLimited = error instanceof ApiError && error.status === 429;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (retryIn > 0) return;
    setBusy(true);
    setError(null);
    try {
      await login(identifier.trim(), password);
      // Auth state change in App swaps to the console (or the role notice).
    } catch (err) {
      setError(err);
      // 429: honour Retry-After when the backend sends one (capped so a
      // bogus header cannot lock the form for hours). Wording stays
      // generic — it never reveals whether the account exists.
      if (err instanceof ApiError && err.status === 429 && err.retryAfterSeconds) {
        setRetryIn(Math.min(err.retryAfterSeconds, 300));
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-gradient-to-br from-headerDeep via-navy to-headerDeep p-4">
      <div className="w-full max-w-md">
        <div className="mb-6 flex flex-col items-center text-center">
          <LogoTile size={72} />
          <h1 className="mt-4 text-2xl font-semibold text-white">MSD School Portal</h1>
          <p className="mt-1 text-sm text-white/80">Admin console — school staff only</p>
          <span className="mt-3 rounded-full border border-gold/60 bg-gold/15 px-2.5 py-0.5 text-xs font-semibold tracking-wide text-goldLight">
            DEMO · synthetic data only
          </span>
        </div>

        <form onSubmit={submit} className="rounded-lg bg-white p-6 shadow-xl" aria-busy={busy}>
          <div className="space-y-4">
            {sessionMessage && !error ? (
              <p
                className="rounded-md border border-gold/50 bg-accentSurface px-4 py-3 text-sm text-accentText"
                role="status"
              >
                {sessionMessage}
              </p>
            ) : null}
            <Field label="Identifier">
              <Input
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                placeholder="admin@demo.msd"
                autoComplete="username"
                required
                autoFocus
              />
            </Field>
            <Field label="Password">
              <Input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                autoComplete="current-password"
                required
              />
            </Field>
            {error ? (
              <div id="login-error">
                <ErrorBanner error={error} />
                {rateLimited ? (
                  <p className="mt-2 text-xs text-secondary" role="status">
                    {retryIn > 0
                      ? `Sign-in is paused for about ${retryIn} more second${retryIn === 1 ? '' : 's'}. Check your identifier and password while you wait, then try once more.`
                      : 'Wait a minute before trying again. Repeated attempts can extend the wait.'}
                  </p>
                ) : null}
              </div>
            ) : null}
            <Button
              type="submit"
              className="w-full py-2"
              aria-describedby={error ? 'login-error' : undefined}
              disabled={busy || retryIn > 0 || !identifier.trim() || !password}
            >
              {busy ? 'Signing in…' : retryIn > 0 ? `Wait ${retryIn}s…` : 'Sign in'}
            </Button>
            <p className="text-center text-xs text-secondary">Backend: {API_BASE}</p>
          </div>
        </form>

        <div className="mt-4 rounded-lg border border-white/15 bg-white/5 p-4 text-sm text-white/85">
          <p className="font-semibold text-goldLight">Seeded demo accounts (synthetic)</p>
          <p className="mt-1 text-white/80">
            Password for every demo account: <code className="font-mono text-white">Demo@12345</code>.
            Click one to fill the identifier.
          </p>
          <ul className="mt-2 space-y-1">
            {DEMO_ACCOUNTS.map((a) => (
              <li key={a.identifier}>
                <button
                  type="button"
                  className="text-left hover:underline"
                  onClick={() => {
                    setIdentifier(a.identifier);
                    setPassword('Demo@12345');
                  }}
                >
                  <code className="font-mono">{a.identifier}</code>
                  <span className="text-white/75"> — {a.role}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </main>
  );
}

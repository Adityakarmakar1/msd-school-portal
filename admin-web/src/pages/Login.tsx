import { useState, type FormEvent } from 'react';
import { API_BASE } from '../lib/api';
import { useAuth } from '../lib/auth';
import { Button, ErrorBanner, Field, Input, LogoTile } from '../components/ui';

const DEMO_ACCOUNTS: { identifier: string; role: string }[] = [
  { identifier: 'admin@demo.msd', role: 'School Admin (full access)' },
  { identifier: 'principal@demo.msd', role: 'Principal (read-only + audit)' },
  { identifier: 'accounts@demo.msd', role: 'Accounts (read students/dashboard)' },
  { identifier: 'teacher@demo.msd', role: 'Teacher — no admin console' },
  { identifier: 'guardian@demo.msd', role: 'Guardian — no admin console' },
  { identifier: 'student@demo.msd', role: 'Student — no admin console' },
];

export function LoginPage() {
  const { login } = useAuth();
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(identifier.trim(), password);
      // Auth state change in App swaps to the console (or the role notice).
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-headerDeep via-navy to-headerDeep p-4">
      <div className="w-full max-w-md">
        <div className="mb-6 flex flex-col items-center text-center">
          <LogoTile size={72} />
          <h1 className="mt-4 text-2xl font-semibold text-white">MSD School Portal</h1>
          <p className="mt-1 text-sm text-white/70">Admin console — school staff only</p>
          <span className="mt-3 rounded-full border border-gold/60 bg-gold/15 px-2.5 py-0.5 text-xs font-semibold tracking-wide text-goldLight">
            DEMO · synthetic data only
          </span>
        </div>

        <form onSubmit={submit} className="rounded-lg bg-white p-6 shadow-xl">
          <div className="space-y-4">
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
            {error ? <ErrorBanner error={error} /> : null}
            <Button type="submit" className="w-full py-2" disabled={busy || !identifier.trim() || !password}>
              {busy ? 'Signing in…' : 'Sign in'}
            </Button>
            <p className="text-center text-xs text-secondary">Backend: {API_BASE}</p>
          </div>
        </form>

        <div className="mt-4 rounded-lg border border-white/15 bg-white/5 p-4 text-sm text-white/85">
          <p className="font-semibold text-goldLight">Seeded demo accounts (synthetic)</p>
          <p className="mt-1 text-white/70">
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
                  <span className="text-white/60"> — {a.role}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

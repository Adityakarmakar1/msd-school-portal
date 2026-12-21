import { useState } from 'react';
import { api } from '../lib/api';
import type { Activation } from '../lib/types';
import { Button, ConfirmDialog, ErrorBanner } from './ui';

/**
 * Row actions shared by Students / Guardians / Staff:
 * invite (re-issue activation token), disable/enable, revoke sessions.
 * Rendered only for school_admin; callers hide it for read-only roles.
 */
export function PersonActions({
  userId,
  displayName,
  accountStatus,
  onToken,
  onChanged,
}: {
  userId: string;
  displayName: string;
  accountStatus?: string | null;
  onToken: (token: Activation, name: string) => void;
  onChanged: () => void;
}) {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [confirm, setConfirm] = useState<'revoke' | 'disable' | null>(null);
  const disabled = accountStatus === 'disabled';

  const run = async (key: string, fn: () => Promise<void>) => {
    setBusy(key);
    setError(null);
    try {
      await fn();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
      setConfirm(null);
    }
  };

  const invite = () =>
    run('invite', async () => {
      const res = await api.post<Activation>(`/admin/users/${userId}/invite`);
      onToken(res, displayName);
      onChanged();
    });

  const toggleDisabled = () =>
    run('toggle', async () => {
      await api.post(`/admin/users/${userId}/${disabled ? 'enable' : 'disable'}`);
      onChanged();
    });

  const revoke = () =>
    run('revoke', async () => {
      await api.post(`/admin/users/${userId}/revoke-sessions`);
      onChanged();
    });

  return (
    <div>
      <div className="flex flex-wrap gap-1">
        <Button variant="secondary" onClick={invite} disabled={busy !== null} title="Issue a new activation token (invalidates the previous one)">
          {busy === 'invite' ? 'Issuing…' : 'Invite'}
        </Button>
        {disabled ? (
          <Button variant="secondary" onClick={toggleDisabled} disabled={busy !== null}>
            {busy === 'toggle' ? 'Enabling…' : 'Enable'}
          </Button>
        ) : (
          <Button variant="danger" onClick={() => setConfirm('disable')} disabled={busy !== null}>
            Disable
          </Button>
        )}
        <Button variant="ghost" onClick={() => setConfirm('revoke')} disabled={busy !== null} title="Sign this user out everywhere">
          Revoke sessions
        </Button>
      </div>
      {error ? (
        <div className="mt-2">
          <ErrorBanner error={error} />
        </div>
      ) : null}
      {confirm === 'disable' ? (
        <ConfirmDialog
          title={`Disable ${displayName}?`}
          message="They will no longer be able to sign in until the account is enabled again."
          confirmLabel="Disable account"
          busy={busy === 'toggle'}
          onConfirm={toggleDisabled}
          onCancel={() => setConfirm(null)}
        />
      ) : null}
      {confirm === 'revoke' ? (
        <ConfirmDialog
          title={`Revoke sessions for ${displayName}?`}
          message="All of their signed-in sessions (refresh tokens) will be revoked immediately. They will need to sign in again."
          confirmLabel="Revoke sessions"
          busy={busy === 'revoke'}
          onConfirm={revoke}
          onCancel={() => setConfirm(null)}
        />
      ) : null}
    </div>
  );
}

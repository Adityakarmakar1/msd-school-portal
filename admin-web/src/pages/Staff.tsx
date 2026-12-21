import { useState, type FormEvent } from 'react';
import { api, qs } from '../lib/api';
import { roleLabel, useAuth } from '../lib/auth';
import { useAsync } from '../lib/hooks';
import type { Activation, Role, StaffMember } from '../lib/types';
import { PersonActions } from '../components/PersonActions';
import {
  Button,
  Card,
  Checkbox,
  EmptyState,
  ErrorBanner,
  Field,
  Input,
  Loading,
  PageHeader,
  ReadOnlyNote,
  StatusPill,
  TokenPanel,
} from '../components/ui';

const STAFF_ROLES: Role[] = ['teacher', 'school_admin', 'principal', 'accounts'];

export function StaffPage() {
  const { user, canWrite } = useAuth();
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [token, setToken] = useState<{ activation: Activation; name: string } | null>(null);
  const [showCreate, setShowCreate] = useState(false);

  const staff = useAsync(
    () => api.get<{ staff: StaffMember[] }>(`/admin/staff${qs({ search: search || undefined })}`),
    [search],
  );

  return (
    <div>
      <PageHeader
        title="Staff"
        subtitle="Teachers and office staff, their roles and class assignments."
        actions={
          canWrite ? (
            <Button onClick={() => setShowCreate((v) => !v)}>
              {showCreate ? 'Close form' : '+ New staff member'}
            </Button>
          ) : undefined
        }
      />
      {!canWrite && user ? <ReadOnlyNote role={roleLabel(user.active_role)} /> : null}
      {token ? (
        <TokenPanel
          token={token.activation.activation_token}
          expiresAt={token.activation.activation_expires_at}
          personName={token.name}
          onDismiss={() => setToken(null)}
        />
      ) : null}

      {canWrite && showCreate ? (
        <div className="mb-4">
          <CreateStaffForm
            onCreated={(activation, name) => {
              setToken({ activation, name });
              setShowCreate(false);
              staff.reload();
            }}
          />
        </div>
      ) : null}

      <Card>
        <form
          className="mb-4 flex flex-wrap items-end gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            setSearch(searchInput.trim());
          }}
        >
          <div className="min-w-56 flex-1">
            <Field label="Search name / identifier">
              <Input value={searchInput} onChange={(e) => setSearchInput(e.target.value)} placeholder="e.g. Verma" />
            </Field>
          </div>
          <Button type="submit" variant="secondary">
            Search
          </Button>
          {search ? (
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setSearchInput('');
                setSearch('');
              }}
            >
              Clear
            </Button>
          ) : null}
        </form>

        {staff.loading ? <Loading label="Loading staff…" /> : null}
        {staff.error ? <ErrorBanner error={staff.error} onRetry={staff.reload} /> : null}
        {staff.data && staff.data.staff.length === 0 ? (
          <EmptyState message="No staff match this search." />
        ) : null}
        {staff.data && staff.data.staff.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Name</th>
                  <th scope="col">Identifier</th>
                  <th scope="col">Roles</th>
                  <th scope="col">Assignments</th>
                  <th scope="col">Account</th>
                  {canWrite ? <th scope="col">Actions</th> : null}
                </tr>
              </thead>
              <tbody>
                {staff.data.staff.map((m) => (
                  <tr key={m.user_id}>
                    <td className="font-medium">{m.display_name}</td>
                    <td className="font-mono text-[13px]">{m.identifier}</td>
                    <td>
                      <span className="flex flex-wrap gap-1">
                        {(m.roles ?? []).map((r) => (
                          <span
                            key={r}
                            className="rounded-full border border-outline bg-slate-50 px-2 py-0.5 text-xs"
                          >
                            {roleLabel(r)}
                          </span>
                        ))}
                      </span>
                    </td>
                    <td>{m.assignments_count ?? '—'}</td>
                    <td>
                      <StatusPill status={m.account_status} />
                    </td>
                    {canWrite ? (
                      <td>
                        <PersonActions
                          userId={m.user_id}
                          displayName={m.display_name}
                          accountStatus={m.account_status}
                          onToken={(activation, name) => setToken({ activation, name })}
                          onChanged={staff.reload}
                        />
                      </td>
                    ) : null}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </Card>
    </div>
  );
}

function CreateStaffForm({
  onCreated,
}: {
  onCreated: (activation: Activation, name: string) => void;
}) {
  const [form, setForm] = useState({ display_name: '', identifier: '', email: '', phone: '' });
  const [roles, setRoles] = useState<Role[]>(['teacher']);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) =>
    setForm((f) => ({ ...f, [k]: e.target.value }));

  const toggleRole = (role: Role, on: boolean) =>
    setRoles((prev) => (on ? [...prev, role] : prev.filter((r) => r !== role)));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (roles.length === 0) {
      setError(new Error('Select at least one role.'));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await api.post<{ person: unknown } & Activation>('/admin/people', {
        kind: 'staff',
        display_name: form.display_name.trim(),
        identifier: form.identifier.trim(),
        email: form.email.trim() || undefined,
        phone: form.phone.trim() || undefined,
        roles,
      });
      onCreated(res, form.display_name.trim());
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card title="Create staff member">
      <form onSubmit={submit} className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field label="Full name *">
          <Input value={form.display_name} onChange={set('display_name')} required />
        </Field>
        <Field label="Identifier (login) *">
          <Input value={form.identifier} onChange={set('identifier')} required placeholder="teacher@demo.msd" />
        </Field>
        <Field label="Email">
          <Input type="email" value={form.email} onChange={set('email')} placeholder="optional" />
        </Field>
        <Field label="Phone">
          <Input value={form.phone} onChange={set('phone')} placeholder="optional" />
        </Field>
        <div className="sm:col-span-2">
          <span className="mb-1 block text-xs font-semibold uppercase tracking-wide text-secondary">
            Roles *
          </span>
          <div className="flex flex-wrap gap-4">
            {STAFF_ROLES.map((r) => (
              <Checkbox
                key={r}
                label={roleLabel(r)}
                checked={roles.includes(r)}
                onChange={(v) => toggleRole(r, v)}
              />
            ))}
          </div>
          <p className="mt-1 text-xs text-secondary">
            A person can hold several roles and switch between them after signing in.
          </p>
        </div>
        <div className="sm:col-span-2">
          {error ? (
            <div className="mb-3">
              <ErrorBanner error={error} />
            </div>
          ) : null}
          <Button type="submit" disabled={busy}>
            {busy ? 'Creating…' : 'Create staff member & issue activation token'}
          </Button>
        </div>
      </form>
    </Card>
  );
}

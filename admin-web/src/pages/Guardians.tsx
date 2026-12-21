import { useState, type FormEvent } from 'react';
import { api, qs } from '../lib/api';
import { roleLabel, useAuth } from '../lib/auth';
import { useAsync } from '../lib/hooks';
import type { Activation, Guardian, GuardianLink, Student } from '../lib/types';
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
  Select,
  StatusPill,
  TokenPanel,
} from '../components/ui';

export function GuardiansPage() {
  const { user, canWrite } = useAuth();
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [token, setToken] = useState<{ activation: Activation; name: string } | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [selected, setSelected] = useState<Guardian | null>(null);

  const guardians = useAsync(
    () => api.get<{ guardians: Guardian[] }>(`/admin/guardians${qs({ search: search || undefined })}`),
    [search],
  );

  return (
    <div>
      <PageHeader
        title="Guardians"
        subtitle="Guardian accounts and their links to students."
        actions={
          canWrite ? (
            <Button onClick={() => setShowCreate((v) => !v)}>
              {showCreate ? 'Close form' : '+ New guardian'}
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
          <CreateGuardianForm
            onCreated={(activation, name) => {
              setToken({ activation, name });
              setShowCreate(false);
              guardians.reload();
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
              <Input value={searchInput} onChange={(e) => setSearchInput(e.target.value)} placeholder="e.g. Sharma" />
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

        {guardians.loading ? <Loading label="Loading guardians…" /> : null}
        {guardians.error ? <ErrorBanner error={guardians.error} onRetry={guardians.reload} /> : null}
        {guardians.data && guardians.data.guardians.length === 0 ? (
          <EmptyState message="No guardians match this search." />
        ) : null}
        {guardians.data && guardians.data.guardians.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Name</th>
                  <th scope="col">Identifier</th>
                  <th scope="col">Email / Phone</th>
                  <th scope="col">Children</th>
                  <th scope="col">Account</th>
                  <th scope="col">Links</th>
                  {canWrite ? <th scope="col">Actions</th> : null}
                </tr>
              </thead>
              <tbody>
                {guardians.data.guardians.map((g) => (
                  <tr key={g.id} className={selected?.id === g.id ? 'bg-accentSurface/60' : undefined}>
                    <td className="font-medium">{g.display_name}</td>
                    <td className="font-mono text-[13px]">{g.identifier}</td>
                    <td>
                      {g.email ?? '—'}
                      {g.phone ? <span className="block text-xs text-secondary">{g.phone}</span> : null}
                    </td>
                    <td>{g.children_count ?? '—'}</td>
                    <td>
                      <StatusPill status={g.account_status} />
                    </td>
                    <td>
                      <Button
                        variant="secondary"
                        onClick={() => setSelected(selected?.id === g.id ? null : g)}
                      >
                        {selected?.id === g.id ? 'Hide children' : 'Manage children'}
                      </Button>
                    </td>
                    {canWrite ? (
                      <td>
                        <PersonActions
                          userId={g.user_id}
                          displayName={g.display_name}
                          accountStatus={g.account_status}
                          onToken={(activation, name) => setToken({ activation, name })}
                          onChanged={guardians.reload}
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

      {selected ? (
        <div className="mt-4">
          <GuardianLinks
            guardian={selected}
            canWrite={canWrite}
            onChanged={guardians.reload}
          />
        </div>
      ) : null}
    </div>
  );
}

function CreateGuardianForm({
  onCreated,
}: {
  onCreated: (activation: Activation, name: string) => void;
}) {
  const [form, setForm] = useState({ display_name: '', identifier: '', email: '', phone: '' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) =>
    setForm((f) => ({ ...f, [k]: e.target.value }));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await api.post<{ person: unknown } & Activation>('/admin/people', {
        kind: 'guardian',
        display_name: form.display_name.trim(),
        identifier: form.identifier.trim(),
        email: form.email.trim() || undefined,
        phone: form.phone.trim() || undefined,
      });
      onCreated(res, form.display_name.trim());
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card title="Create guardian">
      <form onSubmit={submit} className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field label="Full name *">
          <Input value={form.display_name} onChange={set('display_name')} required />
        </Field>
        <Field label="Identifier (login) *">
          <Input value={form.identifier} onChange={set('identifier')} required placeholder="parent@demo.msd" />
        </Field>
        <Field label="Email">
          <Input type="email" value={form.email} onChange={set('email')} placeholder="optional" />
        </Field>
        <Field label="Phone">
          <Input value={form.phone} onChange={set('phone')} placeholder="optional" />
        </Field>
        <div className="sm:col-span-2">
          {error ? (
            <div className="mb-3">
              <ErrorBanner error={error} />
            </div>
          ) : null}
          <Button type="submit" disabled={busy}>
            {busy ? 'Creating…' : 'Create guardian & issue activation token'}
          </Button>
          <p className="mt-2 text-xs text-secondary">
            After creating, use “Manage children” on the guardian’s row to link students.
          </p>
        </div>
      </form>
    </Card>
  );
}

function GuardianLinks({
  guardian,
  canWrite,
  onChanged,
}: {
  guardian: Guardian;
  canWrite: boolean;
  onChanged: () => void;
}) {
  const links = useAsync(
    () =>
      api.get<{ links?: GuardianLink[]; items?: GuardianLink[] }>(
        `/admin/guardian-links${qs({ guardian_id: guardian.id })}`,
      ),
    [guardian.id],
  );
  const students = useAsync(() => api.get<{ students: Student[] }>('/admin/students'), []);

  const [form, setForm] = useState({
    student_id: '',
    relationship: 'mother',
    can_pay: true,
    can_pickup: true,
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [rowBusy, setRowBusy] = useState<string | null>(null);

  const linkList: GuardianLink[] = links.data?.links ?? links.data?.items ?? [];
  const studentName = (link: GuardianLink) =>
    link.student_name ??
    students.data?.students.find((s) => s.id === link.student_id)?.display_name ??
    link.student_id;

  const addLink = async (e: FormEvent) => {
    e.preventDefault();
    if (!form.student_id) return;
    setBusy(true);
    setError(null);
    try {
      await api.post('/admin/guardian-links', {
        guardian_id: guardian.id,
        student_id: form.student_id,
        relationship: form.relationship,
        can_pay: form.can_pay,
        can_pickup: form.can_pickup,
      });
      setForm((f) => ({ ...f, student_id: '' }));
      links.reload();
      onChanged();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  const patchLink = async (link: GuardianLink, patch: Partial<GuardianLink>) => {
    setRowBusy(link.id);
    setError(null);
    try {
      await api.patch(`/admin/guardian-links/${link.id}`, patch);
      links.reload();
      onChanged();
    } catch (err) {
      setError(err);
    } finally {
      setRowBusy(null);
    }
  };

  return (
    <Card title={`Children linked to ${guardian.display_name}`}>
      {error ? (
        <div className="mb-3">
          <ErrorBanner error={error} />
        </div>
      ) : null}
      {links.loading ? <Loading label="Loading links…" /> : null}
      {links.error ? <ErrorBanner error={links.error} onRetry={links.reload} /> : null}
      {links.data && linkList.length === 0 ? (
        <EmptyState message="No children linked yet. Add a link below." />
      ) : null}
      {linkList.length > 0 ? (
        <div className="overflow-x-auto">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Student</th>
                <th scope="col">Relationship</th>
                <th scope="col">Can pay</th>
                <th scope="col">Can pick up</th>
                <th scope="col">Status</th>
                {canWrite ? <th scope="col">Actions</th> : null}
              </tr>
            </thead>
            <tbody>
              {linkList.map((link) => (
                <tr key={link.id}>
                  <td className="font-medium">
                    {studentName(link)}
                    {link.admission_no ? (
                      <span className="block text-xs font-normal text-secondary">{link.admission_no}</span>
                    ) : null}
                  </td>
                  <td className="capitalize">{link.relationship ?? '—'}</td>
                  <td>
                    <Checkbox
                      label=""
                      checked={Boolean(link.can_pay)}
                      disabled={!canWrite || rowBusy === link.id}
                      onChange={(v) => patchLink(link, { can_pay: v })}
                    />
                  </td>
                  <td>
                    <Checkbox
                      label=""
                      checked={Boolean(link.can_pickup)}
                      disabled={!canWrite || rowBusy === link.id}
                      onChange={(v) => patchLink(link, { can_pickup: v })}
                    />
                  </td>
                  <td>
                    <StatusPill status={link.status} />
                  </td>
                  {canWrite ? (
                    <td>
                      <Button
                        variant={link.status === 'active' ? 'danger' : 'secondary'}
                        disabled={rowBusy === link.id}
                        onClick={() =>
                          patchLink(link, {
                            status: link.status === 'active' ? 'inactive' : 'active',
                          })
                        }
                      >
                        {rowBusy === link.id
                          ? 'Saving…'
                          : link.status === 'active'
                            ? 'Deactivate link'
                            : 'Reactivate link'}
                      </Button>
                    </td>
                  ) : null}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      {canWrite ? (
        <form onSubmit={addLink} className="mt-4 grid grid-cols-1 items-end gap-4 border-t border-outline pt-4 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Student">
            <Select
              value={form.student_id}
              onChange={(e) => setForm((f) => ({ ...f, student_id: e.target.value }))}
              required
            >
              <option value="">— Select student —</option>
              {(students.data?.students ?? []).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.display_name}
                  {s.admission_no ? ` (${s.admission_no})` : ''}
                  {s.grade || s.section ? ` · ${[s.grade, s.section].filter(Boolean).join('-')}` : ''}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Relationship">
            <Select
              value={form.relationship}
              onChange={(e) => setForm((f) => ({ ...f, relationship: e.target.value }))}
            >
              {['mother', 'father', 'guardian', 'grandparent', 'sibling', 'other'].map((r) => (
                <option key={r} value={r} className="capitalize">
                  {r}
                </option>
              ))}
            </Select>
          </Field>
          <div className="flex gap-4 pb-2">
            <Checkbox label="Can pay" checked={form.can_pay} onChange={(v) => setForm((f) => ({ ...f, can_pay: v }))} />
            <Checkbox label="Can pick up" checked={form.can_pickup} onChange={(v) => setForm((f) => ({ ...f, can_pickup: v }))} />
          </div>
          <Button type="submit" disabled={busy || !form.student_id}>
            {busy ? 'Linking…' : 'Add link'}
          </Button>
          {students.error ? (
            <p className="text-xs text-secondary lg:col-span-4">
              Student list could not be loaded, so no student can be selected right now.
            </p>
          ) : null}
        </form>
      ) : (
        <p className="mt-3 text-xs text-secondary">Links are read-only for your role.</p>
      )}
    </Card>
  );
}

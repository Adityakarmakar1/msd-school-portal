import { useState, type FormEvent } from 'react';
import { api, qs } from '../lib/api';
import { roleLabel, useAuth } from '../lib/auth';
import { useAsync } from '../lib/hooks';
import type { Activation, Grade, Section, Student } from '../lib/types';
import { PersonActions } from '../components/PersonActions';
import {
  Button,
  Card,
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

export function StudentsPage() {
  const { user, canWrite } = useAuth();
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [sectionFilter, setSectionFilter] = useState('');
  const [token, setToken] = useState<{ activation: Activation; name: string } | null>(null);
  const [showCreate, setShowCreate] = useState(false);

  const students = useAsync(
    () =>
      api.get<{ students: Student[] }>(
        `/admin/students${qs({ search: search || undefined, section_id: sectionFilter || undefined })}`,
      ),
    [search, sectionFilter],
  );

  // Sections + grades for the filter/create selects. Accounts may not be able
  // to read academics — failure here is non-fatal (selects just stay empty).
  const academics = useAsync(async () => {
    const [sections, grades] = await Promise.all([
      api.get<{ items: Section[] }>('/admin/sections'),
      api.get<{ items: Grade[] }>('/admin/grades'),
    ]);
    return { sections: sections.items ?? [], grades: grades.items ?? [] };
  }, []);

  const gradeName = (gradeId: string) =>
    academics.data?.grades.find((g) => g.id === gradeId)?.name ?? '';
  const sectionLabel = (s: Section) => {
    const g = gradeName(s.grade_id);
    return g ? `${g}-${s.name}` : s.name;
  };

  return (
    <div>
      <PageHeader
        title="Students"
        subtitle="Search, create and manage student accounts."
        actions={
          canWrite ? (
            <Button onClick={() => setShowCreate((v) => !v)}>
              {showCreate ? 'Close form' : '+ New student'}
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
          <CreateStudentForm
            sections={academics.data?.sections ?? []}
            sectionLabel={sectionLabel}
            academicsError={academics.error}
            onCreated={(activation, name) => {
              setToken({ activation, name });
              setShowCreate(false);
              students.reload();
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
            <Field label="Search name / admission / identifier">
              <Input
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="e.g. Aarav or MSD-1001"
              />
            </Field>
          </div>
          <div className="w-52">
            <Field label="Section">
              <Select value={sectionFilter} onChange={(e) => setSectionFilter(e.target.value)}>
                <option value="">All sections</option>
                {(academics.data?.sections ?? []).map((s) => (
                  <option key={s.id} value={s.id}>
                    {sectionLabel(s)}
                  </option>
                ))}
              </Select>
            </Field>
          </div>
          <Button type="submit" variant="secondary">
            Search
          </Button>
          {search || sectionFilter ? (
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setSearchInput('');
                setSearch('');
                setSectionFilter('');
              }}
            >
              Clear
            </Button>
          ) : null}
        </form>

        {students.loading ? <Loading label="Loading students…" /> : null}
        {students.error ? <ErrorBanner error={students.error} onRetry={students.reload} /> : null}
        {students.data && students.data.students.length === 0 ? (
          <EmptyState message="No students match. Try a different search, or create/import students." />
        ) : null}
        {students.data && students.data.students.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Name</th>
                  <th scope="col">Admission no.</th>
                  <th scope="col">Grade / Section</th>
                  <th scope="col">Identifier</th>
                  <th scope="col">Account</th>
                  {canWrite ? <th scope="col">Actions</th> : null}
                </tr>
              </thead>
              <tbody>
                {students.data.students.map((s) => (
                  <tr key={s.id}>
                    <td className="font-medium">{s.display_name}</td>
                    <td>{s.admission_no ?? '—'}</td>
                    <td>{[s.grade, s.section].filter(Boolean).join('-') || '—'}</td>
                    <td className="font-mono text-[13px]">{s.identifier}</td>
                    <td>
                      <StatusPill status={s.account_status ?? s.status} />
                    </td>
                    {canWrite ? (
                      <td>
                        <PersonActions
                          userId={s.user_id}
                          displayName={s.display_name}
                          accountStatus={s.account_status}
                          onToken={(activation, name) => setToken({ activation, name })}
                          onChanged={students.reload}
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

function CreateStudentForm({
  sections,
  sectionLabel,
  academicsError,
  onCreated,
}: {
  sections: Section[];
  sectionLabel: (s: Section) => string;
  academicsError: unknown;
  onCreated: (activation: Activation, name: string) => void;
}) {
  const [form, setForm] = useState({
    display_name: '',
    identifier: '',
    admission_no: '',
    section_id: '',
    email: '',
    phone: '',
  });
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
        kind: 'student',
        display_name: form.display_name.trim(),
        identifier: form.identifier.trim(),
        admission_no: form.admission_no.trim() || undefined,
        section_id: form.section_id || undefined,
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
    <Card title="Create student">
      <form onSubmit={submit} className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Field label="Full name *">
          <Input value={form.display_name} onChange={set('display_name')} required placeholder="Aarav Sharma" />
        </Field>
        <Field label="Identifier (login) *">
          <Input value={form.identifier} onChange={set('identifier')} required placeholder="aarav@demo.msd" />
        </Field>
        <Field label="Admission no.">
          <Input value={form.admission_no} onChange={set('admission_no')} placeholder="MSD-1001" />
        </Field>
        <Field label="Section">
          <Select value={form.section_id} onChange={set('section_id')}>
            <option value="">— No section yet —</option>
            {sections.map((s) => (
              <option key={s.id} value={s.id}>
                {sectionLabel(s)}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Email">
          <Input type="email" value={form.email} onChange={set('email')} placeholder="optional" />
        </Field>
        <Field label="Phone">
          <Input value={form.phone} onChange={set('phone')} placeholder="optional" />
        </Field>
        <div className="sm:col-span-2 lg:col-span-3">
          {academicsError ? (
            <p className="mb-2 text-xs text-secondary">
              Sections could not be loaded (check Academic Setup / backend); the student can be
              created without a section.
            </p>
          ) : null}
          {error ? (
            <div className="mb-3">
              <ErrorBanner error={error} />
            </div>
          ) : null}
          <Button type="submit" disabled={busy}>
            {busy ? 'Creating…' : 'Create student & issue activation token'}
          </Button>
          <p className="mt-2 text-xs text-secondary">
            The account starts as “pending activation”. The token is shown once after creation.
            Duplicate identifier/admission returns a conflict error.
          </p>
        </div>
      </form>
    </Card>
  );
}

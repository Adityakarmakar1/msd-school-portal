import { useState, type FormEvent, type ReactNode } from 'react';
import { api } from '../lib/api';
import { roleLabel, useAuth } from '../lib/auth';
import { useAsync } from '../lib/hooks';
import type { AcademicYear, Grade, Section, Subject, Term } from '../lib/types';
import {
  Button,
  Card,
  Checkbox,
  EmptyState,
  ErrorBanner,
  Field,
  handleTabListKeyDown,
  Input,
  Loading,
  PageHeader,
  ReadOnlyNote,
  Select,
  StatusPill,
} from '../components/ui';

type Tab = 'years' | 'terms' | 'grades' | 'sections' | 'subjects';

const TABS: { key: Tab; label: string }[] = [
  { key: 'years', label: 'Academic years' },
  { key: 'terms', label: 'Terms' },
  { key: 'grades', label: 'Grades' },
  { key: 'sections', label: 'Sections' },
  { key: 'subjects', label: 'Subjects' },
];

export function AcademicsPage() {
  const { user, canWrite } = useAuth();
  const [tab, setTab] = useState<Tab>('years');

  return (
    <div>
      <PageHeader title="Academic Setup" subtitle="Years, terms, grades, sections and subjects." />
      {!canWrite && user ? <ReadOnlyNote role={roleLabel(user.active_role)} /> : null}
      <div
        className="mb-4 flex flex-wrap gap-1 border-b border-outline"
        role="tablist"
        aria-label="Academic setup"
        onKeyDown={handleTabListKeyDown}
      >
        {TABS.map((t) => (
          <button
            key={t.key}
            role="tab"
            aria-selected={tab === t.key}
            tabIndex={tab === t.key ? 0 : -1}
            onClick={() => setTab(t.key)}
            className={`-mb-px border-b-2 px-3 py-2 text-sm font-medium ${
              tab === t.key
                ? 'border-gold text-accentText'
                : 'border-transparent text-secondary hover:text-ink'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>
      {tab === 'years' ? <YearsTab canWrite={canWrite} /> : null}
      {tab === 'terms' ? <TermsTab canWrite={canWrite} /> : null}
      {tab === 'grades' ? <GradesTab canWrite={canWrite} /> : null}
      {tab === 'sections' ? <SectionsTab canWrite={canWrite} /> : null}
      {tab === 'subjects' ? <SubjectsTab canWrite={canWrite} /> : null}
    </div>
  );
}

/* ---------- shared bits ---------- */

function ListShell({
  loading,
  error,
  reload,
  empty,
  children,
}: {
  loading: boolean;
  error: unknown;
  reload: () => void;
  empty: boolean;
  children: ReactNode;
}) {
  if (loading) return <Loading />;
  if (error) return <ErrorBanner error={error} onRetry={reload} />;
  if (empty) return <EmptyState message="Nothing here yet — create the first one with the form." />;
  return <div className="overflow-x-auto">{children}</div>;
}

function useCreate(onDone: () => void) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const submit = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await fn();
      onDone();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };
  return { busy, error, submit };
}

const fmtDate = (d?: string | null) => (d ? String(d).slice(0, 10) : '—');

/* ---------- Academic years ---------- */

function YearsTab({ canWrite }: { canWrite: boolean }) {
  const list = useAsync(() => api.get<{ items: AcademicYear[] }>('/admin/academic-years'), []);
  const [form, setForm] = useState({ name: '', starts_on: '', ends_on: '', is_current: false });
  const { busy, error, submit } = useCreate(() => {
    setForm({ name: '', starts_on: '', ends_on: '', is_current: false });
    list.reload();
  });

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    submit(() =>
      api.post('/admin/academic-years', {
        name: form.name.trim(),
        starts_on: form.starts_on || undefined,
        ends_on: form.ends_on || undefined,
        is_current: form.is_current,
      }),
    );
  };

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <div className="lg:col-span-2">
        <Card title="Academic years">
          <ListShell loading={list.loading} error={list.error} reload={list.reload} empty={(list.data?.items.length ?? 0) === 0}>
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Name</th>
                  <th scope="col">Starts</th>
                  <th scope="col">Ends</th>
                  <th scope="col">Current</th>
                </tr>
              </thead>
              <tbody>
                {(list.data?.items ?? []).map((y) => (
                  <tr key={y.id}>
                    <td className="font-medium">{y.name}</td>
                    <td>{fmtDate(y.starts_on)}</td>
                    <td>{fmtDate(y.ends_on)}</td>
                    <td>{y.is_current ? <StatusPill status="active" /> : <span className="text-secondary">—</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </ListShell>
        </Card>
      </div>
      {canWrite ? (
        <Card title="New academic year">
          <form onSubmit={onSubmit} className="space-y-3">
            <Field label="Name *">
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required placeholder="2026–27" />
            </Field>
            <Field label="Starts on">
              <Input type="date" value={form.starts_on} onChange={(e) => setForm({ ...form, starts_on: e.target.value })} />
            </Field>
            <Field label="Ends on">
              <Input type="date" value={form.ends_on} onChange={(e) => setForm({ ...form, ends_on: e.target.value })} />
            </Field>
            <Checkbox label="Current academic year" checked={form.is_current} onChange={(v) => setForm({ ...form, is_current: v })} />
            {error ? <ErrorBanner error={error} /> : null}
            <Button type="submit" disabled={busy} className="w-full">
              {busy ? 'Creating…' : 'Create year'}
            </Button>
          </form>
        </Card>
      ) : null}
    </div>
  );
}

/* ---------- Terms ---------- */

function TermsTab({ canWrite }: { canWrite: boolean }) {
  const list = useAsync(() => api.get<{ items: Term[] }>('/admin/terms'), []);
  const years = useAsync(() => api.get<{ items: AcademicYear[] }>('/admin/academic-years'), []);
  const [form, setForm] = useState({ academic_year_id: '', name: '', starts_on: '', ends_on: '' });
  const { busy, error, submit } = useCreate(() => {
    setForm({ academic_year_id: '', name: '', starts_on: '', ends_on: '' });
    list.reload();
  });

  const yearName = (id: string) => years.data?.items.find((y) => y.id === id)?.name ?? id;

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    submit(() =>
      api.post('/admin/terms', {
        academic_year_id: form.academic_year_id,
        name: form.name.trim(),
        starts_on: form.starts_on || undefined,
        ends_on: form.ends_on || undefined,
      }),
    );
  };

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <div className="lg:col-span-2">
        <Card title="Terms">
          <ListShell loading={list.loading} error={list.error} reload={list.reload} empty={(list.data?.items.length ?? 0) === 0}>
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Name</th>
                  <th scope="col">Academic year</th>
                  <th scope="col">Starts</th>
                  <th scope="col">Ends</th>
                </tr>
              </thead>
              <tbody>
                {(list.data?.items ?? []).map((t) => (
                  <tr key={t.id}>
                    <td className="font-medium">{t.name}</td>
                    <td>{yearName(t.academic_year_id)}</td>
                    <td>{fmtDate(t.starts_on)}</td>
                    <td>{fmtDate(t.ends_on)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </ListShell>
        </Card>
      </div>
      {canWrite ? (
        <Card title="New term">
          <form onSubmit={onSubmit} className="space-y-3">
            <Field label="Academic year *">
              <Select value={form.academic_year_id} onChange={(e) => setForm({ ...form, academic_year_id: e.target.value })} required>
                <option value="">— Select year —</option>
                {(years.data?.items ?? []).map((y) => (
                  <option key={y.id} value={y.id}>
                    {y.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Name *">
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required placeholder="Term 1" />
            </Field>
            <Field label="Starts on">
              <Input type="date" value={form.starts_on} onChange={(e) => setForm({ ...form, starts_on: e.target.value })} />
            </Field>
            <Field label="Ends on">
              <Input type="date" value={form.ends_on} onChange={(e) => setForm({ ...form, ends_on: e.target.value })} />
            </Field>
            {error ? <ErrorBanner error={error} /> : null}
            <Button type="submit" disabled={busy} className="w-full">
              {busy ? 'Creating…' : 'Create term'}
            </Button>
          </form>
        </Card>
      ) : null}
    </div>
  );
}

/* ---------- Grades ---------- */

function GradesTab({ canWrite }: { canWrite: boolean }) {
  const list = useAsync(() => api.get<{ items: Grade[] }>('/admin/grades'), []);
  const [form, setForm] = useState({ name: '', sort_order: '' });
  const { busy, error, submit } = useCreate(() => {
    setForm({ name: '', sort_order: '' });
    list.reload();
  });

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    submit(() =>
      api.post('/admin/grades', {
        name: form.name.trim(),
        sort_order: form.sort_order === '' ? undefined : Number(form.sort_order),
      }),
    );
  };

  const sorted = [...(list.data?.items ?? [])].sort(
    (a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0),
  );

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <div className="lg:col-span-2">
        <Card title="Grades">
          <ListShell loading={list.loading} error={list.error} reload={list.reload} empty={sorted.length === 0}>
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Grade</th>
                  <th scope="col">Sort order</th>
                </tr>
              </thead>
              <tbody>
                {sorted.map((g) => (
                  <tr key={g.id}>
                    <td className="font-medium">{g.name}</td>
                    <td>{g.sort_order ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </ListShell>
        </Card>
      </div>
      {canWrite ? (
        <Card title="New grade">
          <form onSubmit={onSubmit} className="space-y-3">
            <Field label="Name *" hint="As used in CSV import, e.g. VIII">
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required placeholder="VIII" />
            </Field>
            <Field label="Sort order">
              <Input type="number" value={form.sort_order} onChange={(e) => setForm({ ...form, sort_order: e.target.value })} placeholder="8" />
            </Field>
            {error ? <ErrorBanner error={error} /> : null}
            <Button type="submit" disabled={busy} className="w-full">
              {busy ? 'Creating…' : 'Create grade'}
            </Button>
          </form>
        </Card>
      ) : null}
    </div>
  );
}

/* ---------- Sections ---------- */

function SectionsTab({ canWrite }: { canWrite: boolean }) {
  const list = useAsync(() => api.get<{ items: Section[] }>('/admin/sections'), []);
  const grades = useAsync(() => api.get<{ items: Grade[] }>('/admin/grades'), []);
  const [form, setForm] = useState({ grade_id: '', name: '', capacity: '' });
  const { busy, error, submit } = useCreate(() => {
    setForm({ grade_id: '', name: '', capacity: '' });
    list.reload();
  });

  // Grade names joined client-side from the grades list, per the contract.
  const gradeName = (id: string) => grades.data?.items.find((g) => g.id === id)?.name ?? '—';

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    submit(() =>
      api.post('/admin/sections', {
        grade_id: form.grade_id,
        name: form.name.trim(),
        capacity: form.capacity === '' ? undefined : Number(form.capacity),
      }),
    );
  };

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <div className="lg:col-span-2">
        <Card title="Sections">
          <ListShell loading={list.loading} error={list.error} reload={list.reload} empty={(list.data?.items.length ?? 0) === 0}>
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Section</th>
                  <th scope="col">Grade</th>
                  <th scope="col">Capacity</th>
                </tr>
              </thead>
              <tbody>
                {(list.data?.items ?? []).map((s) => (
                  <tr key={s.id}>
                    <td className="font-medium">
                      {gradeName(s.grade_id)}-{s.name}
                    </td>
                    <td>{gradeName(s.grade_id)}</td>
                    <td>{s.capacity ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </ListShell>
        </Card>
      </div>
      {canWrite ? (
        <Card title="New section">
          <form onSubmit={onSubmit} className="space-y-3">
            <Field label="Grade *">
              <Select value={form.grade_id} onChange={(e) => setForm({ ...form, grade_id: e.target.value })} required>
                <option value="">— Select grade —</option>
                {(grades.data?.items ?? []).map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Section name *" hint="As used in CSV import, e.g. A">
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required placeholder="A" />
            </Field>
            <Field label="Capacity">
              <Input type="number" min={1} value={form.capacity} onChange={(e) => setForm({ ...form, capacity: e.target.value })} placeholder="40" />
            </Field>
            {error ? <ErrorBanner error={error} /> : null}
            <Button type="submit" disabled={busy} className="w-full">
              {busy ? 'Creating…' : 'Create section'}
            </Button>
          </form>
        </Card>
      ) : null}
    </div>
  );
}

/* ---------- Subjects ---------- */

function SubjectsTab({ canWrite }: { canWrite: boolean }) {
  const list = useAsync(() => api.get<{ items: Subject[] }>('/admin/subjects'), []);
  const [form, setForm] = useState({ name: '', code: '' });
  const { busy, error, submit } = useCreate(() => {
    setForm({ name: '', code: '' });
    list.reload();
  });

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    submit(() =>
      api.post('/admin/subjects', {
        name: form.name.trim(),
        code: form.code.trim() || undefined,
      }),
    );
  };

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <div className="lg:col-span-2">
        <Card title="Subjects">
          <ListShell loading={list.loading} error={list.error} reload={list.reload} empty={(list.data?.items.length ?? 0) === 0}>
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Subject</th>
                  <th scope="col">Code</th>
                </tr>
              </thead>
              <tbody>
                {(list.data?.items ?? []).map((s) => (
                  <tr key={s.id}>
                    <td className="font-medium">{s.name}</td>
                    <td className="font-mono text-[13px]">{s.code ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </ListShell>
        </Card>
      </div>
      {canWrite ? (
        <Card title="New subject">
          <form onSubmit={onSubmit} className="space-y-3">
            <Field label="Name *">
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required placeholder="Mathematics" />
            </Field>
            <Field label="Code">
              <Input value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} placeholder="MATH" />
            </Field>
            {error ? <ErrorBanner error={error} /> : null}
            <Button type="submit" disabled={busy} className="w-full">
              {busy ? 'Creating…' : 'Create subject'}
            </Button>
          </form>
        </Card>
      ) : null}
    </div>
  );
}

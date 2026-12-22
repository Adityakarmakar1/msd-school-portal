import { useState, type FormEvent } from 'react';
import { fmtDateKolkata, fmtDateTimeKolkata, m4Api } from '../lib/api';
import { roleLabel, useAuth } from '../lib/auth';
import { useAsync } from '../lib/hooks';
import { classLabel, useAcademicsLookups } from '../lib/lookups';
import type { Homework, HomeworkDetail } from '../lib/types';
import {
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorBanner,
  Field,
  Input,
  Loading,
  Modal,
  PageHeader,
  ReadOnlyNote,
  Select,
  StatusPill,
  SuccessBanner,
  Textarea,
} from '../components/ui';

export function HomeworkPage() {
  const { user, canWrite } = useAuth();
  const [sectionId, setSectionId] = useState('');
  const [subjectId, setSubjectId] = useState('');
  const [status, setStatus] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);

  const lookups = useAcademicsLookups();
  const list = useAsync(
    () =>
      m4Api.homeworkList({
        section_id: sectionId || undefined,
        subject_id: subjectId || undefined,
        status: status || undefined,
      }),
    [sectionId, subjectId, status],
  );

  // Accounts has no homework access (backend 403); nav hides this page and
  // this guard covers a mid-session role switch (same pattern as Attendance).
  if (user?.active_role === 'accounts') {
    return (
      <div>
        <PageHeader title="Homework" />
        <Card>
          <EmptyState message="Homework is not available for the Accounts role. Switch to School Admin or Principal to view homework." />
        </Card>
      </div>
    );
  }

  const items = list.data ?? [];
  const overdueCount = items.filter((h) => h.is_overdue).length;
  const pendingTotal = items.reduce((sum, h) => sum + (h.counts?.pending ?? 0), 0);
  const completedTotal = items.reduce((sum, h) => sum + (h.counts?.completed ?? 0), 0);
  const grandTotal = items.reduce((sum, h) => sum + (h.counts?.total ?? 0), 0);

  return (
    <div>
      <PageHeader
        title="Homework"
        subtitle="Homework across sections with completion counts. Click a row for per-student status."
        actions={
          canWrite ? (
            <Button onClick={() => setShowCreate((v) => !v)}>
              {showCreate ? 'Close form' : '+ New homework'}
            </Button>
          ) : undefined
        }
      />
      {!canWrite && user ? <ReadOnlyNote role={roleLabel(user.active_role)} /> : null}
      {success ? <SuccessBanner message={success} /> : null}

      {canWrite && showCreate ? (
        <div className="mb-4">
          <HomeworkForm
            onDone={(msg) => {
              setShowCreate(false);
              setSuccess(msg);
              list.reload();
            }}
          />
        </div>
      ) : null}

      <Card>
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <Field label="Section">
            <Select value={sectionId} onChange={(e) => setSectionId(e.target.value)} aria-label="Filter by section">
              <option value="">All sections</option>
              {(lookups.data?.sections ?? []).map((s) => (
                <option key={s.id} value={s.id}>
                  {lookups.data?.sectionLabel(s)}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Subject">
            <Select value={subjectId} onChange={(e) => setSubjectId(e.target.value)} aria-label="Filter by subject">
              <option value="">All subjects</option>
              {(lookups.data?.subjects ?? []).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Status">
            <Select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter by status">
              <option value="">All statuses</option>
              <option value="draft">Draft</option>
              <option value="published">Published</option>
              <option value="archived">Archived</option>
            </Select>
          </Field>
          {(sectionId || subjectId || status) && (
            <Button
              variant="secondary"
              onClick={() => {
                setSectionId('');
                setSubjectId('');
                setStatus('');
              }}
            >
              Clear filters
            </Button>
          )}
        </div>

        {list.loading ? <Loading label="Loading homework…" /> : null}
        {list.error ? <ErrorBanner error={list.error} onRetry={list.reload} /> : null}
        {list.data && items.length === 0 ? (
          <EmptyState message="No homework matches these filters." />
        ) : null}

        {items.length > 0 ? (
          <>
            <p className="mb-3 text-sm text-secondary" role="status">
              {items.length} homework item(s)
              {overdueCount > 0 ? (
                <>
                  {' · '}
                  <strong className="text-danger">{overdueCount} overdue</strong>
                </>
              ) : null}
              {grandTotal > 0
                ? ` · ${completedTotal} of ${grandTotal} student submissions in · ${pendingTotal} pending`
                : ''}
            </p>
            <div className="overflow-x-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Title</th>
                    <th>Class</th>
                    <th>Subject</th>
                    <th>Due</th>
                    <th>Status</th>
                    <th>Completion</th>
                    <th aria-label="Actions" />
                  </tr>
                </thead>
                <tbody>
                  {items.map((h) => (
                    <tr key={h.id} className={h.is_overdue ? 'bg-danger/5' : undefined}>
                      <td>
                        <span className="font-medium text-ink">{h.title}</span>
                        {h.teacher ? (
                          <span className="block text-xs text-secondary">{h.teacher}</span>
                        ) : null}
                      </td>
                      <td>{classLabel(h.grade, h.section)}</td>
                      <td>{h.subject ?? '—'}</td>
                      <td>
                        {fmtDateKolkata(h.due_at)}
                        {h.is_overdue ? (
                          <span className="ml-2">
                            <StatusPill status="overdue" />
                          </span>
                        ) : null}
                      </td>
                      <td>
                        <StatusPill status={h.status} />
                      </td>
                      <td>{completionLabel(h)}</td>
                      <td className="text-right">
                        <Button variant="secondary" onClick={() => setSelectedId(h.id)}>
                          View
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : null}
      </Card>

      {selectedId ? (
        <HomeworkDetailModal
          id={selectedId}
          canWrite={canWrite}
          onClose={() => setSelectedId(null)}
          onChanged={(msg) => {
            setSuccess(msg);
            list.reload();
          }}
        />
      ) : null}
    </div>
  );
}

function completionLabel(h: Homework): string {
  if (!h.counts || h.counts.total === 0) return '—';
  const done = h.counts.completed;
  const pct = Math.round((done / h.counts.total) * 100);
  return `${done} of ${h.counts.total} (${pct}%)${h.counts.pending > 0 ? ` · ${h.counts.pending} pending` : ''}`;
}

function HomeworkDetailModal({
  id,
  canWrite,
  onClose,
  onChanged,
}: {
  id: string;
  canWrite: boolean;
  onClose: () => void;
  onChanged: (msg: string) => void;
}) {
  const detail = useAsync(() => m4Api.homeworkDetail(id), [id]);
  const [editing, setEditing] = useState(false);
  const [confirmPublish, setConfirmPublish] = useState(false);
  const [confirmArchive, setConfirmArchive] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const hw: HomeworkDetail | null = detail.data;

  const publish = async () => {
    setBusy(true);
    setError(null);
    try {
      await m4Api.publishHomework(id);
      setConfirmPublish(false);
      onChanged('Homework published.');
      detail.reload();
    } catch (err) {
      setError(err);
      setConfirmPublish(false);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal title={hw ? hw.title : 'Homework detail'} onCancel={onClose}>
      {detail.loading ? <Loading label="Loading homework…" /> : null}
      {detail.error ? <ErrorBanner error={detail.error} onRetry={detail.reload} /> : null}
      {error ? (
        <div className="mb-3">
          <ErrorBanner error={error} />
        </div>
      ) : null}
      {hw ? (
        <div className="space-y-4">
          <dl className="grid grid-cols-1 gap-x-4 gap-y-2 min-[480px]:grid-cols-2 text-sm">
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">Class</dt>
              <dd>{classLabel(hw.grade, hw.section)}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">Subject</dt>
              <dd>{hw.subject ?? '—'}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">Due</dt>
              <dd>
                {fmtDateKolkata(hw.due_at)}{' '}
                {hw.is_overdue ? <StatusPill status="overdue" /> : null}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">Status</dt>
              <dd>
                <StatusPill status={hw.status} />
              </dd>
            </div>
          </dl>
          {hw.description ? (
            <p className="whitespace-pre-wrap rounded-md bg-slate-50 px-3 py-2 text-sm text-ink">
              {hw.description}
            </p>
          ) : null}

          <p className="text-xs text-secondary">
            Submission: {hw.submission_type === 'text' ? 'text submitted in app' : 'offline work, marked done in app'}
            {hw.attachments_status === 'disabled_no_storage'
              ? ' · Attachments disabled (no file storage yet)'
              : ''}
          </p>
          {hw.counts ? (
            <div className="grid grid-cols-2 gap-2 text-center sm:grid-cols-4">
              {[
                ['Students', hw.counts.total],
                ['Done', hw.counts.completed],
                ['Pending', hw.counts.pending],
                ['Overdue', hw.counts.overdue],
              ].map(([label, value]) => (
                <div key={label} className="rounded-md border border-outline px-2 py-2">
                  <p className={`text-lg font-semibold ${label === 'Overdue' && Number(value) > 0 ? 'text-danger' : 'text-navy'}`}>
                    {value}
                  </p>
                  <p className="text-xs text-secondary">{label}</p>
                </div>
              ))}
            </div>
          ) : null}

          {hw.students.length > 0 ? (
            <div className="max-h-64 overflow-y-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Student</th>
                    <th>Admission no.</th>
                    <th>Status</th>
                    <th>Submitted</th>
                  </tr>
                </thead>
                <tbody>
                  {hw.students.map((s) => (
                    <tr key={s.student_id} className={s.is_overdue ? 'bg-danger/5' : undefined}>
                      <td className="font-medium text-ink">{s.display_name}</td>
                      <td>{s.admission_no ?? '—'}</td>
                      <td>
                        <StatusPill status={s.is_overdue && s.status === 'pending' ? 'overdue' : s.status} />
                      </td>
                      <td>{fmtDateTimeKolkata(s.submitted_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState message="No per-student completion records returned for this homework." />
          )}

          {canWrite ? (
            <div className="flex flex-wrap gap-2 border-t border-outline pt-3">
              <Button variant="secondary" onClick={() => setEditing((v) => !v)}>
                {editing ? 'Close editor' : 'Edit'}
              </Button>
              {hw.status === 'draft' ? (
                <Button onClick={() => setConfirmPublish(true)}>Publish</Button>
              ) : null}
              {hw.status !== 'archived' ? (
                <Button variant="danger" onClick={() => setConfirmArchive(true)}>
                  Archive
                </Button>
              ) : null}
            </div>
          ) : (
            <p className="border-t border-outline pt-3 text-xs text-secondary">
              Read-only for your role — no write actions.
            </p>
          )}
          {canWrite && editing ? (
            <HomeworkForm
              existing={hw}
              onDone={(msg) => {
                setEditing(false);
                onChanged(msg);
                detail.reload();
              }}
            />
          ) : null}
        </div>
      ) : null}
      {confirmArchive ? (
        <ConfirmDialog
          title="Archive homework?"
          message="Archived homework is hidden from students and guardians and can no longer be edited or published."
          confirmLabel="Archive"
          busy={busy}
          onConfirm={async () => {
            setBusy(true);
            setError(null);
            try {
              await m4Api.archiveHomework(id);
              setConfirmArchive(false);
              onChanged('Homework archived.');
              detail.reload();
            } catch (err) {
              setError(err);
              setConfirmArchive(false);
            } finally {
              setBusy(false);
            }
          }}
          onCancel={() => setConfirmArchive(false)}
        />
      ) : null}
      {confirmPublish ? (
        <ConfirmDialog
          title="Publish homework?"
          message="Students and guardians in this section will be able to see this homework. Draft edits may no longer be possible after publishing."
          confirmLabel="Publish"
          busy={busy}
          onConfirm={publish}
          onCancel={() => setConfirmPublish(false)}
        />
      ) : null}
    </Modal>
  );
}

function HomeworkForm({
  existing,
  onDone,
}: {
  existing?: HomeworkDetail;
  onDone: (msg: string) => void;
}) {
  const lookups = useAcademicsLookups();
  const [form, setForm] = useState({
    title: existing?.title ?? '',
    description: existing?.description ?? '',
    section_id: existing?.section_id ?? '',
    subject_id: existing?.subject_id ?? '',
    due_date: existing?.due_at ? existing.due_at.slice(0, 10) : '',
    submission_type: (existing?.submission_type === 'text' ? 'text' : 'offline') as 'offline' | 'text',
    publish: false,
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (existing) {
        await m4Api.updateHomework(existing.id, {
          title: form.title.trim(),
          description: form.description.trim(),
          due_date: form.due_date,
          submission_type: form.submission_type,
        });
        onDone('Homework updated.');
      } else {
        await m4Api.createHomework({
          title: form.title.trim(),
          description: form.description.trim(),
          section_id: form.section_id,
          subject_id: form.subject_id,
          due_date: form.due_date,
          submission_type: form.submission_type,
          publish: form.publish,
        });
        onDone(form.publish ? 'Homework created and published.' : 'Homework draft created.');
      }
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card title={existing ? 'Edit homework' : 'New homework'}>
      <form onSubmit={onSubmit} className="space-y-3">
        {error ? <ErrorBanner error={error} /> : null}
        <Field label="Title">
          <Input
            required
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            placeholder="e.g. Fractions worksheet — exercises 1 to 10"
          />
        </Field>
        <Field label="Instructions">
          <Textarea
            rows={3}
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            placeholder="What students need to do…"
          />
        </Field>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <Field label={existing ? 'Section (fixed)' : 'Section'}>
            <Select
              required
              disabled={Boolean(existing)}
              value={form.section_id}
              onChange={(e) => setForm({ ...form, section_id: e.target.value })}
            >
              <option value="">Select section…</option>
              {(lookups.data?.sections ?? []).map((s) => (
                <option key={s.id} value={s.id}>
                  {lookups.data?.sectionLabel(s)}
                </option>
              ))}
            </Select>
          </Field>
          <Field label={existing ? 'Subject (fixed)' : 'Subject'}>
            <Select
              required
              disabled={Boolean(existing)}
              value={form.subject_id}
              onChange={(e) => setForm({ ...form, subject_id: e.target.value })}
            >
              <option value="">Select subject…</option>
              {(lookups.data?.subjects ?? []).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Due date">
            <Input
              required
              type="date"
              value={form.due_date}
              onChange={(e) => setForm({ ...form, due_date: e.target.value })}
            />
          </Field>
          <Field label="Submission type">
            <Select
              value={form.submission_type}
              onChange={(e) =>
                setForm({ ...form, submission_type: e.target.value as 'offline' | 'text' })
              }
            >
              <option value="offline">Offline work (mark done)</option>
              <option value="text">Text submitted in app</option>
            </Select>
          </Field>
        </div>
        {!existing ? (
          <label className="inline-flex cursor-pointer items-center gap-2 text-sm">
            <input
              type="checkbox"
              className="h-4 w-4 accent-[#D89A15]"
              checked={form.publish}
              onChange={(e) => setForm({ ...form, publish: e.target.checked })}
            />
            Publish immediately (otherwise saved as draft)
          </label>
        ) : null}
        <div>
          <Button type="submit" disabled={busy}>
            {busy ? 'Saving…' : existing ? 'Save changes' : 'Create homework'}
          </Button>
        </div>
      </form>
    </Card>
  );
}

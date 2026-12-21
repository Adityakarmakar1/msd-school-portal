import { useState, type FormEvent } from 'react';
import { m3Api, todayKolkata } from '../lib/api';
import { roleLabel, useAuth } from '../lib/auth';
import { useAsync } from '../lib/hooks';
import type { AttendanceSession, AttendanceStatus, RosterEntry, SectionDay } from '../lib/types';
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

const STATUSES: AttendanceStatus[] = ['present', 'absent', 'late', 'leave'];

function sectionLabel(s: { grade: string | null; section: string | null }): string {
  return [s.grade, s.section].filter(Boolean).join('-') || '—';
}

/** % present+late among marked students; null when nothing is marked. */
function pct(day: SectionDay): string {
  const { present, late, marked } = day.counts;
  if (marked === 0) return '—';
  return `${(((present + late) / marked) * 100).toFixed(1)}%`;
}

export function AttendancePage() {
  const { user, canWrite } = useAuth();
  const [date, setDate] = useState(todayKolkata());
  const [selected, setSelected] = useState<SectionDay | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const overview = useAsync(() => m3Api.attendanceOverview(date), [date]);

  // Accounts has no attendance access at all (backend 403); the nav hides this
  // page for that role, and this guard covers a mid-session role switch.
  if (user?.active_role === 'accounts') {
    return (
      <div>
        <PageHeader title="Attendance" />
        <Card>
          <EmptyState message="Attendance is not available for the Accounts role. Switch to School Admin or Principal to view registers." />
        </Card>
      </div>
    );
  }

  const totals = overview.data?.totals;

  return (
    <div>
      <PageHeader
        title="Attendance"
        subtitle="Section registers by day (school timezone, Asia/Kolkata). Click a section to see its roster."
        actions={
          <div className="flex items-end gap-2">
            <Field label="Date">
              <Input
                type="date"
                value={date}
                max={todayKolkata()}
                onChange={(e) => {
                  setDate(e.target.value);
                  setSelected(null);
                  setSuccess(null);
                }}
              />
            </Field>
            <Button variant="secondary" onClick={() => setDate(todayKolkata())}>
              Today
            </Button>
          </div>
        }
      />
      {!canWrite && user ? <ReadOnlyNote role={roleLabel(user.active_role)} /> : null}
      {success ? <SuccessBanner message={success} /> : null}

      {totals ? (
        <div className="mb-4 grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[
            {
              label: 'Submitted / locked',
              value: `${totals.submitted_or_locked} of ${totals.sections}`,
              hint: `${totals.submitted} submitted · ${totals.locked} locked`,
            },
            {
              label: 'Pending',
              value: String(totals.pending),
              hint: `${totals.draft} draft · ${totals.not_started} not started`,
            },
            {
              label: 'Sections',
              value: String(totals.sections),
              hint: `Registers for ${overview.data?.date ?? date}`,
            },
            {
              label: 'Date',
              value: overview.data?.date ?? date,
              hint: 'School timezone (Asia/Kolkata)',
            },
          ].map((c) => (
            <div key={c.label} className="rounded-lg border border-outline bg-white p-4 shadow-sm">
              <p className="text-xs font-semibold uppercase tracking-wide text-secondary">{c.label}</p>
              <p className="mt-1 text-2xl font-semibold text-navy">{c.value}</p>
              <p className="mt-1 text-xs text-secondary">{c.hint}</p>
            </div>
          ))}
        </div>
      ) : null}

      <Card title={`Section registers — ${date}`}>
        {overview.loading ? <Loading label="Loading attendance overview…" /> : null}
        {overview.error ? <ErrorBanner error={overview.error} onRetry={overview.reload} /> : null}
        {overview.data && overview.data.sections.length === 0 ? (
          <EmptyState message="No sections exist yet. Create sections in Academic Setup first." />
        ) : null}
        {overview.data && overview.data.sections.length > 0 ? (
          <>
            <div className="overflow-x-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Section</th>
                    <th scope="col">Register</th>
                    <th scope="col">Present</th>
                    <th scope="col">Absent</th>
                    <th scope="col">Late</th>
                    <th scope="col">Leave</th>
                    <th scope="col">Unmarked</th>
                    <th scope="col">Total</th>
                    <th scope="col">% present</th>
                    <th scope="col">
                      <span className="sr-only">Open</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {overview.data.sections.map((day) => (
                    <tr
                      key={day.section_id}
                      className={selected?.section_id === day.section_id ? 'bg-accentSurface/60' : ''}
                    >
                      <td className="font-medium">{sectionLabel(day)}</td>
                      <td>
                        <StatusPill status={day.status} />
                        {day.status === 'draft' || day.status === 'not_started' ? (
                          <span className="ml-1.5 text-xs text-secondary">pending</span>
                        ) : null}
                      </td>
                      <td>{day.counts.present}</td>
                      <td>{day.counts.absent}</td>
                      <td>{day.counts.late}</td>
                      <td>{day.counts.leave}</td>
                      <td>{day.counts.unmarked}</td>
                      <td>{day.counts.total}</td>
                      <td className="font-medium">{pct(day)}</td>
                      <td>
                        <Button
                          variant="secondary"
                          onClick={() => {
                            setSelected(day);
                            setSuccess(null);
                          }}
                        >
                          View roster
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="mt-2 text-xs text-secondary">
              % present = (present + late) ÷ marked students. Draft counts change until the
              register is submitted.
            </p>
          </>
        ) : null}
      </Card>

      {selected ? (
        <div className="mt-4">
          {selected.session_id ? (
            <SessionDetail
              key={selected.session_id}
              sessionId={selected.session_id}
              canWrite={canWrite}
              onMutated={(msg) => {
                setSuccess(msg);
                overview.reload();
              }}
            />
          ) : (
            <Card title={`${sectionLabel(selected)} — ${selected.date}`}>
              <EmptyState
                message={`No register has been started for ${sectionLabel(selected)} on ${selected.date} yet. The class teacher starts it in the mobile app; there is no roster to show until then.`}
              />
            </Card>
          )}
        </div>
      ) : null}
    </div>
  );
}

/* ---------- Session detail: roster + admin actions ---------- */

function SessionDetail({
  sessionId,
  canWrite,
  onMutated,
}: {
  sessionId: string;
  canWrite: boolean;
  onMutated: (msg: string) => void;
}) {
  const detail = useAsync(() => m3Api.attendanceSession(sessionId), [sessionId]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [confirmLock, setConfirmLock] = useState(false);
  const [unlockOpen, setUnlockOpen] = useState(false);
  const [correcting, setCorrecting] = useState<RosterEntry | null>(null);

  const session: AttendanceSession | null = detail.data;

  const run = async (fn: () => Promise<AttendanceSession>, msg: string) => {
    setBusy(true);
    setError(null);
    try {
      await fn(); // success is only reported after the server responds
      setConfirmLock(false);
      setUnlockOpen(false);
      setCorrecting(null);
      detail.reload();
      onMutated(msg);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  if (detail.loading) {
    return (
      <Card title="Register">
        <Loading label="Loading roster…" />
      </Card>
    );
  }
  if (detail.error || !session) {
    return (
      <Card title="Register">
        <ErrorBanner error={detail.error ?? new Error('Register not found.')} onRetry={detail.reload} />
      </Card>
    );
  }

  const label = sectionLabel(session);
  const lockDisabledReason = !canWrite
    ? 'Only a School Admin can lock a register'
    : session.status === 'locked'
      ? 'Already locked'
      : session.status === 'draft'
        ? 'Lock is available after the register is submitted'
        : undefined;
  const unlockDisabledReason = !canWrite
    ? 'Only a School Admin can unlock a register'
    : session.status === 'draft'
      ? 'A draft register is already open for editing'
      : undefined;
  const correctionDisabledReason = !canWrite
    ? 'Only a School Admin can correct a register'
    : session.status === 'draft'
      ? 'Corrections apply after submit; drafts are edited by the teacher'
      : undefined;

  return (
    <Card
      title={`${label} register — ${session.date}`}
      actions={
        <div className="flex flex-wrap items-center gap-2">
          <StatusPill status={session.status} />
          <Button
            variant="secondary"
            disabled={busy || Boolean(lockDisabledReason)}
            title={lockDisabledReason}
            onClick={() => setConfirmLock(true)}
          >
            Lock register
          </Button>
          <Button
            variant="secondary"
            disabled={busy || Boolean(unlockDisabledReason)}
            title={unlockDisabledReason}
            onClick={() => setUnlockOpen(true)}
          >
            Unlock…
          </Button>
        </div>
      }
    >
      <p className="mb-3 text-sm text-secondary">
        {session.counts.present} present · {session.counts.absent} absent · {session.counts.late}{' '}
        late · {session.counts.leave} leave · {session.counts.unmarked} unmarked of{' '}
        {session.counts.total} students.
        {session.status === 'draft'
          ? ' This register is still a draft — marks are not final and guardians have not been notified.'
          : null}
      </p>
      {error && !unlockOpen && !correcting ? (
        <div className="mb-3">
          <ErrorBanner error={error} />
        </div>
      ) : null}

      {session.roster.length === 0 ? (
        <EmptyState message="No students are enrolled in this section." />
      ) : (
        <div className="overflow-x-auto">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Student</th>
                <th scope="col">Admission no.</th>
                <th scope="col">Status</th>
                <th scope="col">Note</th>
                <th scope="col">
                  <span className="sr-only">Correct</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {session.roster.map((r) => (
                <tr key={r.student_id}>
                  <td className="font-medium">{r.display_name}</td>
                  <td className="font-mono text-[13px]">{r.admission_no ?? '—'}</td>
                  <td>
                    {r.status ? (
                      <StatusPill status={r.status} />
                    ) : (
                      <span className="text-xs text-secondary">unmarked</span>
                    )}
                  </td>
                  <td className="text-secondary">{r.note ?? '—'}</td>
                  <td>
                    <Button
                      variant="ghost"
                      disabled={busy || Boolean(correctionDisabledReason)}
                      title={correctionDisabledReason}
                      onClick={() => {
                        setError(null);
                        setCorrecting(r);
                      }}
                    >
                      Correct…
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {!canWrite ? (
        <p className="mt-2 text-xs text-secondary">
          Lock, unlock and corrections are School Admin actions — disabled for your role.
        </p>
      ) : null}

      {confirmLock ? (
        <ConfirmDialog
          title={`Lock the ${label} register?`}
          message={`The ${session.date} register for ${label} will become locked. Teachers can no longer edit it; a School Admin can still unlock it or record a correction with a reason.`}
          confirmLabel="Lock register"
          busy={busy}
          onCancel={() => setConfirmLock(false)}
          onConfirm={() =>
            run(() => m3Api.lockSession(session.id), `${label} register for ${session.date} is now locked.`)
          }
        />
      ) : null}

      {unlockOpen ? (
        <ReasonDialog
          title={`Unlock the ${label} register`}
          description={
            session.status === 'locked'
              ? 'Unlocking moves the register back to submitted. A reason is required and is recorded in the audit log.'
              : 'Unlocking a submitted register reopens it as a draft for teacher editing. A reason is required and is recorded in the audit log.'
          }
          confirmLabel="Unlock register"
          busy={busy}
          error={error}
          onCancel={() => setUnlockOpen(false)}
          onSubmit={(reason) =>
            run(
              () => m3Api.unlockSession(session.id, reason),
              `${label} register for ${session.date} has been unlocked.`,
            )
          }
        />
      ) : null}

      {correcting ? (
        <CorrectionDialog
          entry={correcting}
          busy={busy}
          error={error}
          onCancel={() => setCorrecting(null)}
          onSubmit={(status, note, reason) =>
            run(
              () =>
                m3Api.correctSession(session.id, reason, [
                  { student_id: correcting.student_id, status, note: note || undefined },
                ]),
              `${correcting.display_name} corrected to ${status} in the ${label} register.`,
            )
          }
        />
      ) : null}
    </Card>
  );
}

function ReasonDialog({
  title,
  description,
  confirmLabel,
  busy,
  error,
  onCancel,
  onSubmit,
}: {
  title: string;
  description: string;
  confirmLabel: string;
  busy: boolean;
  error: unknown;
  onCancel: () => void;
  onSubmit: (reason: string) => void;
}) {
  const [reason, setReason] = useState('');
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (reason.trim()) onSubmit(reason.trim());
  };
  return (
    <Modal title={title} onCancel={onCancel}>
      <form onSubmit={submit} className="space-y-3">
        <p className="text-sm text-secondary">{description}</p>
        <Field label="Reason *">
          <Textarea
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            required
            rows={3}
            className="font-sans"
            placeholder="Why is this change being made?"
          />
        </Field>
        {error ? <ErrorBanner error={error} /> : null}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" type="button" onClick={onCancel} disabled={busy}>
            Cancel
          </Button>
          <Button type="submit" disabled={busy || !reason.trim()}>
            {busy ? 'Working…' : confirmLabel}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

function CorrectionDialog({
  entry,
  busy,
  error,
  onCancel,
  onSubmit,
}: {
  entry: RosterEntry;
  busy: boolean;
  error: unknown;
  onCancel: () => void;
  onSubmit: (status: AttendanceStatus, note: string, reason: string) => void;
}) {
  const [status, setStatus] = useState<AttendanceStatus>(entry.status ?? 'present');
  const [note, setNote] = useState(entry.note ?? '');
  const [reason, setReason] = useState('');
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (reason.trim()) onSubmit(status, note.trim(), reason.trim());
  };
  return (
    <Modal title={`Correct attendance — ${entry.display_name}`} onCancel={onCancel}>
      <form onSubmit={submit} className="space-y-3">
        <p className="text-sm text-secondary">
          Current status: <strong className="text-ink">{entry.status ?? 'unmarked'}</strong>. The
          correction and your reason are recorded in the audit log. Marking a student absent sends
          the in-app absence alert to their guardians; removing an absence does not retract an
          alert already delivered.
        </p>
        <Field label="New status *">
          <Select value={status} onChange={(e) => setStatus(e.target.value as AttendanceStatus)}>
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Note (optional)">
          <Input value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. arrived with parent" />
        </Field>
        <Field label="Reason for correction *">
          <Textarea
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            required
            rows={3}
            className="font-sans"
            placeholder="Why is this mark being corrected?"
          />
        </Field>
        {error ? <ErrorBanner error={error} /> : null}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" type="button" onClick={onCancel} disabled={busy}>
            Cancel
          </Button>
          <Button type="submit" disabled={busy || !reason.trim()}>
            {busy ? 'Working…' : 'Save correction'}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

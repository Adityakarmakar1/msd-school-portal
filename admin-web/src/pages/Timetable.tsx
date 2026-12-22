import { useEffect, useState, type FormEvent } from 'react';
import { ApiError, api, qs } from '../lib/api';
import { roleLabel, useAuth } from '../lib/auth';
import { useAsync } from '../lib/hooks';
import type { Grade, Section, StaffMember, Subject, TimetableData, TimetablePeriod } from '../lib/types';
import {
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorBanner,
  Field,
  Input,
  Loading,
  PageHeader,
  ReadOnlyNote,
  Select,
  StatusPill,
} from '../components/ui';

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

export function TimetablePage() {
  const { user, canWrite } = useAuth();
  const [sectionId, setSectionId] = useState('');
  const [notice, setNotice] = useState<string | null>(null);

  const sections = useAsync(async () => {
    const [secs, grades] = await Promise.all([
      api.get<{ items: Section[] }>('/admin/sections'),
      api.get<{ items: Grade[] }>('/admin/grades'),
    ]);
    return { sections: secs.items ?? [], grades: grades.items ?? [] };
  }, []);

  // Default to the first section once loaded.
  useEffect(() => {
    if (!sectionId && sections.data?.sections.length) {
      setSectionId(sections.data.sections[0].id);
    }
  }, [sections.data, sectionId]);

  const timetable = useAsync(
    () =>
      sectionId
        ? api.get<TimetableData>(`/admin/timetable${qs({ section_id: sectionId })}`)
        : Promise.resolve<TimetableData>({ version: null, periods: [] }),
    [sectionId],
  );

  const sectionLabel = (s: Section) => {
    const g = sections.data?.grades.find((gr) => gr.id === s.grade_id)?.name;
    return g ? `${g}-${s.name}` : s.name;
  };

  const periodsByDay = (day: number) =>
    (timetable.data?.periods ?? [])
      .filter((p) => p.day_of_week === day)
      .sort((a, b) => a.period_no - b.period_no);

  return (
    <div>
      <PageHeader
        title="Timetable"
        subtitle="Draft periods per section. Publishing makes the version visible and starts a fresh draft for further edits."
      />
      {!canWrite && user ? <ReadOnlyNote role={roleLabel(user.active_role)} /> : null}
      {notice ? (
        <p className="mb-4 rounded-md border border-success/30 bg-success/5 px-4 py-2.5 text-sm text-success" role="status">
          {notice}
        </p>
      ) : null}

      <div className="mb-4 flex flex-wrap items-end gap-3">
        <div className="w-64">
          <Field label="Section">
            <Select value={sectionId} onChange={(e) => setSectionId(e.target.value)}>
              <option value="">— Select section —</option>
              {(sections.data?.sections ?? []).map((s) => (
                <option key={s.id} value={s.id}>
                  {sectionLabel(s)}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        <div className="flex items-center gap-2 pb-1 text-sm">
          <span className="text-secondary">Version</span>
          <span className="font-semibold">{timetable.data?.version?.number ?? '—'}</span>
          <StatusPill status={timetable.data?.version?.status} />
        </div>
        {canWrite ? (
          <PublishButton
            onPublished={(msg) => {
              setNotice(msg);
              timetable.reload();
            }}
          />
        ) : null}
      </div>

      {sections.loading ? <Loading label="Loading sections…" /> : null}
      {sections.error ? <ErrorBanner error={sections.error} onRetry={sections.reload} /> : null}
      {sections.data && sections.data.sections.length === 0 ? (
        <Card>
          <EmptyState message="No sections yet. Create grades and sections in Academic Setup first." />
        </Card>
      ) : null}

      {sectionId ? (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
          <div className="xl:col-span-2">
            <Card title="Week view (Mon–Sat)">
              {timetable.loading ? <Loading label="Loading timetable…" /> : null}
              {timetable.error ? <ErrorBanner error={timetable.error} onRetry={timetable.reload} /> : null}
              {timetable.data && timetable.data.periods.length === 0 ? (
                <EmptyState message="No periods in this draft yet. Add the first period with the form." />
              ) : null}
              {timetable.data && timetable.data.periods.length > 0 ? (
                <div className="space-y-5">
                  {DAYS.map((dayName, i) => {
                    const day = i + 1;
                    const periods = periodsByDay(day);
                    return (
                      <div key={dayName}>
                        <h3 className="mb-2 text-sm font-semibold text-navy">{dayName}</h3>
                        {periods.length === 0 ? (
                          <p className="text-sm text-secondary">No periods.</p>
                        ) : (
                          <div className="overflow-x-auto">
                            <table className="data-table">
                              <thead>
                                <tr>
                                  <th scope="col">Period</th>
                                  <th scope="col">Time</th>
                                  <th scope="col">Subject</th>
                                  <th scope="col">Teacher</th>
                                  <th scope="col">Room</th>
                                  {canWrite ? <th scope="col">Actions</th> : null}
                                </tr>
                              </thead>
                              <tbody>
                                {periods.map((p) => (
                                  <PeriodRow
                                    key={p.id}
                                    period={p}
                                    canWrite={canWrite}
                                    onDeleted={timetable.reload}
                                  />
                                ))}
                              </tbody>
                            </table>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              ) : null}
            </Card>
          </div>
          {canWrite ? (
            <AddPeriodForm sectionId={sectionId} onAdded={timetable.reload} />
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

function PeriodRow({
  period,
  canWrite,
  onDeleted,
}: {
  period: TimetablePeriod;
  canWrite: boolean;
  onDeleted: () => void;
}) {
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const remove = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.delete(`/admin/timetable/periods/${period.id}`);
      setConfirm(false);
      onDeleted();
    } catch (err) {
      setError(err);
      setConfirm(false);
    } finally {
      setBusy(false);
    }
  };

  return (
    <tr>
      <td className="font-medium">{period.period_no}</td>
      <td className="whitespace-nowrap">
        {String(period.start_time).slice(0, 5)}–{String(period.end_time).slice(0, 5)}
      </td>
      <td>{period.subject ?? '—'}</td>
      <td>{period.teacher ?? '—'}</td>
      <td>{period.room ?? '—'}</td>
      {canWrite ? (
        <td>
          <Button variant="danger" onClick={() => setConfirm(true)} disabled={busy}>
            Delete
          </Button>
          {error ? (
            <div className="mt-2">
              <ErrorBanner error={error} />
            </div>
          ) : null}
          {confirm ? (
            <ConfirmDialog
              title="Delete this period?"
              message={`${period.subject ?? 'Period'} · period ${period.period_no} (${String(period.start_time).slice(0, 5)}–${String(period.end_time).slice(0, 5)}) will be removed from the draft.`}
              confirmLabel="Delete period"
              busy={busy}
              onConfirm={remove}
              onCancel={() => setConfirm(false)}
            />
          ) : null}
        </td>
      ) : null}
    </tr>
  );
}

function PublishButton({ onPublished }: { onPublished: (msg: string) => void }) {
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const publish = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.post<{ version?: { number?: number | string; status?: string }; number?: number | string; status?: string }>(
        '/admin/timetable/publish',
      );
      const number = res.version?.number ?? res.number;
      setConfirm(false);
      onPublished(
        `Timetable published${number !== undefined ? ` (version ${number})` : ''}. A new draft is open for further edits.`,
      );
    } catch (err) {
      setError(err);
      setConfirm(false);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="pb-0.5">
      <Button onClick={() => setConfirm(true)} disabled={busy}>
        Publish timetable
      </Button>
      {error ? (
        <div className="mt-2">
          <ErrorBanner error={error} />
        </div>
      ) : null}
      {confirm ? (
        <ConfirmDialog
          title="Publish the timetable?"
          message="The current draft becomes the published version for students, guardians and teachers. Further edits will go into a new draft."
          confirmLabel="Publish"
          busy={busy}
          onConfirm={publish}
          onCancel={() => setConfirm(false)}
        />
      ) : null}
    </div>
  );
}

function AddPeriodForm({ sectionId, onAdded }: { sectionId: string; onAdded: () => void }) {
  const subjects = useAsync(() => api.get<{ items: Subject[] }>('/admin/subjects'), []);
  const staff = useAsync(() => api.get<{ staff: StaffMember[] }>('/admin/staff'), []);
  const teachers = (staff.data?.staff ?? []).filter((m) => m.roles?.includes('teacher'));

  const [form, setForm] = useState({
    subject_id: '',
    teacher_user_id: '',
    day_of_week: '1',
    period_no: '1',
    start_time: '08:00',
    end_time: '08:45',
    room: '',
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [conflict, setConflict] = useState<string | null>(null);

  const set = (k: keyof typeof form) => (e: { target: { value: string } }) =>
    setForm((f) => ({ ...f, [k]: e.target.value }));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setConflict(null);
    try {
      await api.post('/admin/timetable/periods', {
        section_id: sectionId,
        subject_id: form.subject_id,
        teacher_user_id: form.teacher_user_id,
        day_of_week: Number(form.day_of_week),
        period_no: Number(form.period_no),
        start_time: form.start_time,
        end_time: form.end_time,
        room: form.room.trim() || undefined,
      });
      onAdded();
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setConflict(
          `Slot conflict: ${err.message} The section, teacher or room is already booked at this day/period in the current draft — pick a different slot.`,
        );
      } else {
        setError(err);
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card title="Add period">
      <form onSubmit={submit} className="space-y-3">
        <Field label="Subject *">
          <Select value={form.subject_id} onChange={set('subject_id')} required>
            <option value="">— Select subject —</option>
            {(subjects.data?.items ?? []).map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
                {s.code ? ` (${s.code})` : ''}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Teacher *">
          <Select value={form.teacher_user_id} onChange={set('teacher_user_id')} required>
            <option value="">— Select teacher —</option>
            {teachers.map((t) => (
              <option key={t.user_id} value={t.user_id}>
                {t.display_name} ({t.identifier})
              </option>
            ))}
          </Select>
        </Field>
        {staff.data && teachers.length === 0 ? (
          <p className="text-xs text-secondary">
            No staff with the teacher role yet — create one on the Staff page.
          </p>
        ) : null}
        <div className="grid grid-cols-1 gap-3 min-[480px]:grid-cols-2">
          <Field label="Day *">
            <Select value={form.day_of_week} onChange={set('day_of_week')}>
              {DAYS.map((d, i) => (
                <option key={d} value={i + 1}>
                  {d}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Period no. *">
            <Input type="number" min={1} max={12} value={form.period_no} onChange={set('period_no')} required />
          </Field>
          <Field label="Start *">
            <Input type="time" value={form.start_time} onChange={set('start_time')} required />
          </Field>
          <Field label="End *">
            <Input type="time" value={form.end_time} onChange={set('end_time')} required />
          </Field>
        </div>
        <Field label="Room">
          <Input value={form.room} onChange={set('room')} placeholder="e.g. R-12" />
        </Field>
        {conflict ? (
          <p className="rounded-md border border-danger/30 bg-danger/5 px-3 py-2 text-sm text-danger" role="alert">
            {conflict}
          </p>
        ) : null}
        {error ? <ErrorBanner error={error} /> : null}
        {subjects.error || staff.error ? (
          <p className="text-xs text-secondary">
            Subjects/teachers could not be loaded fully — check the backend and retry.
          </p>
        ) : null}
        <Button type="submit" disabled={busy} className="w-full">
          {busy ? 'Adding…' : 'Add period to draft'}
        </Button>
      </form>
    </Card>
  );
}

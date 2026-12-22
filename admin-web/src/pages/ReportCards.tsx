import { useState } from 'react';
import { ApiError, api, fmtDateTimeKolkata, m4Api, qs } from '../lib/api';
import { roleLabel, useAuth } from '../lib/auth';
import { useAsync } from '../lib/hooks';
import { classLabel, useAcademicsLookups } from '../lib/lookups';
import type { GradeBand, ReportCard, Student } from '../lib/types';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Field,
  Input,
  Loading,
  LogoTile,
  PageHeader,
  ReadOnlyNote,
  Select,
  SuccessBanner,
} from '../components/ui';

export function ReportCardsPage() {
  const { user, canWrite } = useAuth();
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [sectionId, setSectionId] = useState('');
  const [studentId, setStudentId] = useState('');
  const [termId, setTermId] = useState('');

  const lookups = useAcademicsLookups();
  const students = useAsync(
    () =>
      api.get<{ students: Student[] }>(
        `/admin/students${qs({ search: search || undefined, section_id: sectionId || undefined })}`,
      ),
    [search, sectionId],
  );
  const report = useAsync(
    () => (studentId ? m4Api.reportCard(studentId, termId || undefined) : Promise.resolve(null)),
    [studentId, termId],
  );

  if (user?.active_role === 'accounts') {
    return (
      <div>
        <PageHeader title="Report Cards" />
        <Card>
          <EmptyState message="Report cards are not available for the Accounts role. Switch to School Admin or Principal to view report cards." />
        </Card>
      </div>
    );
  }

  const studentList = students.data?.students ?? [];

  return (
    <div>
      <PageHeader
        title="Report Cards"
        subtitle="Published results per student and term, with attendance. Print uses a clean report-card layout."
        actions={
          report.data ? (
            <Button onClick={() => window.print()} className="print:hidden">
              Print report card
            </Button>
          ) : undefined
        }
      />
      {!canWrite && user ? (
        <div className="print:hidden">
          <ReadOnlyNote role={roleLabel(user.active_role)} />
        </div>
      ) : null}

      <div className="print:hidden">
        <Card title="Choose student">
          <div className="flex flex-wrap items-end gap-3">
            <Field label="Search students">
              <div className="flex gap-2">
                <Input
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Name or admission no."
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') setSearch(searchInput.trim());
                  }}
                />
                <Button variant="secondary" onClick={() => setSearch(searchInput.trim())}>
                  Search
                </Button>
              </div>
            </Field>
            <Field label="Section">
              <Select
                value={sectionId}
                aria-label="Filter students by section"
                onChange={(e) => {
                  setSectionId(e.target.value);
                  setStudentId('');
                }}
              >
                <option value="">All sections</option>
                {(lookups.data?.sections ?? []).map((s) => (
                  <option key={s.id} value={s.id}>
                    {lookups.data?.sectionLabel(s)}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Student">
              <Select
                value={studentId}
                aria-label="Select student"
                onChange={(e) => setStudentId(e.target.value)}
              >
                <option value="">
                  {students.loading ? 'Loading students…' : 'Select student…'}
                </option>
                {studentList.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.display_name}
                    {s.admission_no ? ` (${s.admission_no})` : ''}
                    {s.grade || s.section ? ` · ${classLabel(s.grade ?? null, s.section ?? null)}` : ''}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Term">
              <Select value={termId} aria-label="Select term" onChange={(e) => setTermId(e.target.value)}>
                <option value="">Current / all published</option>
                {(lookups.data?.terms ?? []).map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </Select>
            </Field>
          </div>
          {students.error ? (
            <div className="mt-3">
              <ErrorBanner error={students.error} onRetry={students.reload} />
            </div>
          ) : null}
          {students.data && studentList.length === 0 ? (
            <EmptyState message="No students match this search." />
          ) : null}
        </Card>
      </div>

      <div className="mt-4">
        {!studentId ? (
          <Card>
            <EmptyState message="Select a student above to view their report card." />
          </Card>
        ) : report.loading ? (
          <Loading label="Loading report card…" />
        ) : report.error ? (
          <ErrorBanner error={report.error} onRetry={report.reload} />
        ) : report.data ? (
          <ReportCardView card={report.data} />
        ) : null}
      </div>

      <div className="mt-4 print:hidden">
        <GradeBandsCard canWrite={canWrite} />
      </div>
    </div>
  );
}

function fmtNum(n: number | null): string {
  if (n === null) return '—';
  return Number.isInteger(n) ? String(n) : n.toFixed(1);
}

function fmtPct(n: number | null): string {
  return n === null ? '—' : `${n.toFixed(1)}%`;
}

function ReportCardView({ card }: { card: ReportCard }) {
  const scored = card.subjects.filter((s) => !s.is_absent && !s.is_exempt && s.marks_obtained !== null);
  const totalObtained =
    card.total_obtained ?? (scored.length > 0 ? scored.reduce((sum, s) => sum + (s.marks_obtained ?? 0), 0) : null);
  const totalMax =
    card.total_max ??
    (scored.length > 0 && scored.every((s) => s.max_marks !== null)
      ? scored.reduce((sum, s) => sum + (s.max_marks ?? 0), 0)
      : null);
  const percentage =
    card.percentage ??
    (totalObtained !== null && totalMax !== null && totalMax > 0
      ? (totalObtained / totalMax) * 100
      : null);

  return (
    <section
      id="report-card-print"
      className="rounded-lg border border-outline bg-white shadow-sm"
      aria-label={`Report card for ${card.display_name}`}
    >
      <header className="flex items-center gap-3 border-b-2 border-gold px-6 py-4">
        <LogoTile size={52} />
        <div>
          <h2 className="text-lg font-semibold text-navy">MSD Public School</h2>
          <p className="text-sm text-secondary">
            Report card{card.term ? ` · ${card.term}` : ''} · synthetic demo data
          </p>
        </div>
        <span className="ml-auto rounded-full border border-gold/50 bg-accentSurface px-2.5 py-0.5 text-xs font-semibold text-accentText">
          DEMO
        </span>
      </header>

      <dl className="grid grid-cols-1 gap-x-6 gap-y-2 min-[480px]:grid-cols-2 px-6 py-4 text-sm sm:grid-cols-4">
        <div>
          <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">Student</dt>
          <dd className="font-medium text-ink">{card.display_name}</dd>
        </div>
        <div>
          <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">Admission no.</dt>
          <dd>{card.admission_no ?? '—'}</dd>
        </div>
        <div>
          <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">Class</dt>
          <dd>{classLabel(card.grade, card.section)}</dd>
        </div>
        <div>
          <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">Term</dt>
          <dd>{card.term ?? '—'}</dd>
        </div>
      </dl>

      <div className="px-6 pb-2">
        {card.subjects.length === 0 ? (
          <EmptyState message="No published marks for this student in the selected term yet. Unpublished marks are never shown on a report card." />
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                <th>Subject</th>
                <th>Assessment</th>
                <th>Marks</th>
                <th>Max</th>
                <th>%</th>
                <th>Grade</th>
              </tr>
            </thead>
            <tbody>
              {card.subjects.map((s, i) => {
                const pct =
                  s.percentage ??
                  (s.marks_obtained !== null && s.max_marks
                    ? (s.marks_obtained / s.max_marks) * 100
                    : null);
                return (
                  <tr key={`${s.subject}-${i}`}>
                    <td className="font-medium text-ink">
                      {s.subject}
                      {s.absent_count > 0 || s.exempt_count > 0 ? (
                        <span className="block text-xs font-normal text-secondary">
                          {[
                            s.absent_count > 0 ? `${s.absent_count} absent` : null,
                            s.exempt_count > 0 ? `${s.exempt_count} exempt` : null,
                          ]
                            .filter(Boolean)
                            .join(' · ')}{' '}
                          (excluded from totals)
                        </span>
                      ) : null}
                    </td>
                    <td>{s.assessment ?? '—'}</td>
                    <td>
                      {s.is_absent ? (
                        <span className="text-danger">Absent</span>
                      ) : s.is_exempt ? (
                        <span className="text-secondary">Exempt</span>
                      ) : (
                        fmtNum(s.marks_obtained)
                      )}
                    </td>
                    <td>{fmtNum(s.max_marks)}</td>
                    <td>{s.is_absent || s.is_exempt ? '—' : fmtPct(pct)}</td>
                    <td>{s.is_absent || s.is_exempt ? '—' : (s.grade ?? '—')}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      <dl className="grid grid-cols-2 gap-x-6 gap-y-3 border-t border-outline px-6 py-4 text-sm sm:grid-cols-4">
        <div>
          <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">Total</dt>
          <dd className="text-base font-semibold text-navy">
            {fmtNum(totalObtained)} / {fmtNum(totalMax)}
          </dd>
        </div>
        <div>
          <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">Percentage</dt>
          <dd className="text-base font-semibold text-navy">{fmtPct(percentage)}</dd>
        </div>
        <div>
          <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">Overall grade</dt>
          <dd className="text-base font-semibold text-navy">{card.overall_grade ?? '—'}</dd>
        </div>
        <div>
          <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">Attendance</dt>
          <dd className="text-base font-semibold text-navy">
            {fmtPct(card.attendance_percentage)}
            {card.attendance_present !== null && card.attendance_total !== null ? (
              <span className="ml-1 text-xs font-normal text-secondary">
                ({card.attendance_present} of {card.attendance_total} days)
              </span>
            ) : null}
          </dd>
        </div>
      </dl>

      {card.remarks ? (
        <p className="border-t border-outline px-6 py-3 text-sm text-ink">
          <span className="font-semibold">Remarks: </span>
          {card.remarks}
        </p>
      ) : null}
      <footer className="border-t border-outline px-6 py-3 text-xs text-secondary">
        {card.grade_bands_note ??
          (card.grade_bands_are_demo
            ? 'Demo grade bands — school grading policy not yet confirmed.'
            : 'Grades use the school’s configured grade bands.')}{' '}
        Absent/exempt are shown distinctly from zero and excluded from totals.
        {card.rank_status ? ' Class rank is not shown (policy not confirmed).' : ''}
        {card.generated_at ? ` Generated ${fmtDateTimeKolkata(card.generated_at)}.` : ''}
      </footer>
    </section>
  );
}

function GradeBandsCard({ canWrite }: { canWrite: boolean }) {
  const bands = useAsync(() => m4Api.gradeBands(), []);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<GradeBand[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [readOnlyApi, setReadOnlyApi] = useState(false);

  const startEdit = () => {
    setDraft((bands.data?.bands ?? []).map((b) => ({ ...b })));
    setEditing(true);
    setError(null);
    setSuccess(null);
  };

  const save = async () => {
    const invalidBand = draft.find(
      (b) =>
        !b.grade.trim() ||
        !Number.isFinite(b.min_percentage) ||
        !Number.isFinite(b.max_percentage) ||
        b.min_percentage < 0 ||
        b.max_percentage > 100 ||
        b.min_percentage > b.max_percentage,
    );
    if (invalidBand) {
      setError(new Error('Each band needs a grade label and a valid 0–100 range (min ≤ max).'));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await m4Api.updateGradeBands(draft);
      setEditing(false);
      setSuccess('Grade bands updated.');
      bands.reload();
    } catch (err) {
      if (err instanceof ApiError && [403, 404, 405].includes(err.status)) {
        // Backend exposes bands read-only — say so instead of pretending.
        setReadOnlyApi(true);
        setEditing(false);
        setError(
          new Error(
            'Grade bands are read-only in the backend (demo seed). Editing is not available yet.',
          ),
        );
      } else {
        setError(err);
      }
    } finally {
      setBusy(false);
    }
  };

  const rows = editing ? draft : (bands.data?.bands ?? []);

  return (
    <Card
      title="Grade bands"
      actions={
        canWrite && !readOnlyApi && bands.data && bands.data.bands.length > 0 ? (
          editing ? (
            <span className="flex gap-2">
              <Button onClick={save} disabled={busy}>
                {busy ? 'Saving…' : 'Save bands'}
              </Button>
              <Button variant="secondary" onClick={() => setEditing(false)} disabled={busy}>
                Cancel
              </Button>
            </span>
          ) : (
            <Button variant="secondary" onClick={startEdit}>
              Edit bands
            </Button>
          )
        ) : undefined
      }
    >
      <p className="mb-3 text-xs text-secondary">
        {bands.data?.areDemo
          ? 'Demo seed bands — the school must confirm its official grade bands before real use.'
          : 'Configured grade bands.'}
        Bands must not overlap; the backend rejects overlapping ranges.
        {!canWrite ? ' Read-only for your role.' : ''}
        {readOnlyApi ? ' The backend exposes these read-only.' : ''}
      </p>
      {success ? <SuccessBanner message={success} /> : null}
      {error ? (
        <div className="mb-3">
          <ErrorBanner error={error} />
        </div>
      ) : null}
      {bands.loading ? <Loading label="Loading grade bands…" /> : null}
      {bands.error ? (
        <p className="text-sm text-secondary">
          Grade bands are not available from the backend yet
          {bands.error instanceof ApiError ? ` (${bands.error.status})` : ''}. Report-card grades
          above come from the backend as published.
        </p>
      ) : null}
      {bands.data && rows.length === 0 ? (
        <EmptyState message="No grade bands configured." />
      ) : null}
      {rows.length > 0 ? (
        <div className="overflow-x-auto">
          <table className="data-table">
            <thead>
              <tr>
                <th>Grade</th>
                <th>Min %</th>
                <th>Max %</th>
                <th>Source</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((b, i) => (
                <tr key={b.id ?? `${b.grade}-${i}`}>
                  <td className="font-semibold text-navy">
                    {editing ? (
                      <Input
                        value={b.grade}
                        aria-label="Grade label"
                        className="w-20"
                        onChange={(e) =>
                          setDraft((prev) => prev.map((x, j) => (j === i ? { ...x, grade: e.target.value } : x)))
                        }
                      />
                    ) : (
                      b.grade
                    )}
                  </td>
                  <td>
                    {editing ? (
                      <Input
                        type="number"
                        min={0}
                        max={100}
                        step="any"
                        value={b.min_percentage}
                        aria-label={`Minimum percentage for ${b.grade}`}
                        className="w-24"
                        onChange={(e) =>
                          setDraft((prev) =>
                            prev.map((x, j) => (j === i ? { ...x, min_percentage: Number(e.target.value) } : x)),
                          )
                        }
                      />
                    ) : (
                      fmtNum(b.min_percentage)
                    )}
                  </td>
                  <td>
                    {editing ? (
                      <Input
                        type="number"
                        min={0}
                        max={100}
                        step="any"
                        value={b.max_percentage}
                        aria-label={`Maximum percentage for ${b.grade}`}
                        className="w-24"
                        onChange={(e) =>
                          setDraft((prev) =>
                            prev.map((x, j) => (j === i ? { ...x, max_percentage: Number(e.target.value) } : x)),
                          )
                        }
                      />
                    ) : (
                      fmtNum(b.max_percentage)
                    )}
                  </td>
                  <td>{b.is_demo ? 'Demo seed' : 'School configured'}{b.status && b.status !== 'active' ? ` · ${b.status}` : ''}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </Card>
  );
}

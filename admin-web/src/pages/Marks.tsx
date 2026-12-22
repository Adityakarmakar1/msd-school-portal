import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { ApiError, fmtDateKolkata, fmtDateTimeKolkata, m4Api } from '../lib/api';
import { roleLabel, useAuth } from '../lib/auth';
import { useAsync } from '../lib/hooks';
import { classLabel, useAcademicsLookups } from '../lib/lookups';
import type { AssessmentDetail, MarkVersion } from '../lib/types';
import {
  Button,
  Card,
  Checkbox,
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

const WORKFLOW = ['draft', 'submitted', 'approved', 'published'] as const;

export function MarksPage() {
  const { user, canWrite } = useAuth();
  const [sectionId, setSectionId] = useState('');
  const [status, setStatus] = useState('');
  const [termId, setTermId] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);

  const lookups = useAcademicsLookups();
  const list = useAsync(
    () =>
      m4Api.assessmentList({
        section_id: sectionId || undefined,
        status: status || undefined,
        term_id: termId || undefined,
      }),
    [sectionId, status, termId],
  );

  if (user?.active_role === 'accounts') {
    return (
      <div>
        <PageHeader title="Marks" />
        <Card>
          <EmptyState message="Marks are not available for the Accounts role. Switch to School Admin or Principal to view assessments." />
        </Card>
      </div>
    );
  }

  const items = list.data ?? [];
  const awaitingApproval = items.filter((a) => a.status === 'submitted').length;
  const awaitingPublish = items.filter((a) => a.status === 'approved').length;

  return (
    <div>
      <PageHeader
        title="Marks"
        subtitle="Assessments move draft → submitted → approved → published. Click one to open its marks grid."
        actions={
          canWrite ? (
            <Button onClick={() => setShowCreate((v) => !v)}>
              {showCreate ? 'Close form' : '+ New assessment'}
            </Button>
          ) : undefined
        }
      />
      {!canWrite && user ? <ReadOnlyNote role={roleLabel(user.active_role)} /> : null}
      {success ? <SuccessBanner message={success} /> : null}

      {canWrite && showCreate ? (
        <div className="mb-4">
          <AssessmentForm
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
          <Field label="Term">
            <Select value={termId} onChange={(e) => setTermId(e.target.value)} aria-label="Filter by term">
              <option value="">All terms</option>
              {(lookups.data?.terms ?? []).map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Status">
            <Select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter by status">
              <option value="">All statuses</option>
              {WORKFLOW.map((s) => (
                <option key={s} value={s}>
                  {s[0].toUpperCase() + s.slice(1)}
                </option>
              ))}
            </Select>
          </Field>
          {(sectionId || status || termId) && (
            <Button
              variant="secondary"
              onClick={() => {
                setSectionId('');
                setStatus('');
                setTermId('');
              }}
            >
              Clear filters
            </Button>
          )}
        </div>

        {list.loading ? <Loading label="Loading assessments…" /> : null}
        {list.error ? <ErrorBanner error={list.error} onRetry={list.reload} /> : null}
        {list.data && items.length === 0 ? (
          <EmptyState message="No assessments match these filters." />
        ) : null}

        {items.length > 0 ? (
          <>
            <p className="mb-3 text-sm text-secondary" role="status">
              {items.length} assessment(s)
              {awaitingApproval > 0 ? ` · ${awaitingApproval} awaiting approval` : ''}
              {awaitingPublish > 0 ? ` · ${awaitingPublish} awaiting publish` : ''}
            </p>
            <div className="overflow-x-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Assessment</th>
                    <th>Class</th>
                    <th>Subject</th>
                    <th>Term</th>
                    <th>Max</th>
                    <th>Marks entered</th>
                    <th>Status</th>
                    <th aria-label="Actions" />
                  </tr>
                </thead>
                <tbody>
                  {items.map((a) => (
                    <tr key={a.id}>
                      <td>
                        <span className="font-medium text-ink">{a.title}</span>
                        <span className="block text-xs text-secondary">
                          {[a.assessment_type, a.assessment_date ? fmtDateKolkata(a.assessment_date) : null]
                            .filter(Boolean)
                            .join(' · ')}
                        </span>
                      </td>
                      <td>{classLabel(a.grade, a.section)}</td>
                      <td>{a.subject ?? '—'}</td>
                      <td>{a.term ?? '—'}</td>
                      <td>{a.max_marks || '—'}</td>
                      <td>
                        {a.entered_count !== null && a.total_students !== null
                          ? `${a.entered_count} of ${a.total_students}`
                          : '—'}
                      </td>
                      <td>
                        <StatusPill status={a.status} />
                      </td>
                      <td className="text-right">
                        <Button variant="secondary" onClick={() => setSelectedId(a.id)}>
                          Open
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
        <AssessmentDetailModal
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

interface GridRow {
  student_id: string;
  display_name: string;
  admission_no: string | null;
  value: string;
  absent: boolean;
  exempt: boolean;
  grade: string | null;
  originalValue: string;
  originalAbsent: boolean;
  originalExempt: boolean;
}

function toRows(detail: AssessmentDetail): GridRow[] {
  return detail.marks.map((m) => ({
    student_id: m.student_id,
    display_name: m.display_name,
    admission_no: m.admission_no,
    value: m.marks_obtained === null ? '' : String(m.marks_obtained),
    absent: m.is_absent,
    exempt: m.is_exempt,
    grade: m.grade,
    originalValue: m.marks_obtained === null ? '' : String(m.marks_obtained),
    originalAbsent: m.is_absent,
    originalExempt: m.is_exempt,
  }));
}

type PendingAction = 'submit' | 'approve' | 'publish' | null;

function AssessmentDetailModal({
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
  const detail = useAsync(() => m4Api.assessmentDetail(id), [id]);
  const [rows, setRows] = useState<GridRow[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [pending, setPending] = useState<PendingAction>(null);
  const [correcting, setCorrecting] = useState(false);
  const [returning, setReturning] = useState(false);
  const [returnRemarks, setReturnRemarks] = useState('');
  const [reason, setReason] = useState('');
  const [versions, setVersions] = useState<MarkVersion[] | null>(null);
  const [versionsError, setVersionsError] = useState<string | null>(null);
  const [versionsLoading, setVersionsLoading] = useState(false);

  const a = detail.data;
  useEffect(() => {
    if (a) setRows(toRows(a));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [a?.id, a?.status, a?.updated_at]);

  const editable = Boolean(canWrite && a && (a.status === 'draft' || correcting));
  const dirty = useMemo(
    () => rows.some((r) => r.value !== r.originalValue || r.absent !== r.originalAbsent || r.exempt !== r.originalExempt),
    [rows],
  );
  const invalid = useMemo(() => {
    if (!a) return [];
    return rows.filter((r) => {
      if (r.absent || r.exempt || r.value === '') return false;
      const n = Number(r.value);
      return !Number.isFinite(n) || n < 0 || n > a.max_marks;
    });
  }, [rows, a]);
  const missing = rows.filter((r) => !r.absent && !r.exempt && r.value === '').length;

  const run = async (fn: () => Promise<unknown>, msg: string) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await fn();
      setNotice(msg);
      onChanged(msg);
      detail.reload();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
      setPending(null);
    }
  };

  const markInputs = (onlyChanged: boolean) =>
    rows
      .filter(
        (r) =>
          !onlyChanged ||
          r.value !== r.originalValue ||
          r.absent !== r.originalAbsent ||
          r.exempt !== r.originalExempt,
      )
      .map((r) => ({
        student_id: r.student_id,
        marks_obtained: r.absent || r.exempt || r.value === '' ? null : Number(r.value),
        is_absent: r.absent,
        is_exempt: r.exempt,
      }));

  const saveMarks = () => {
    const entered = markInputs(false).filter(
      (m) => m.is_absent || m.is_exempt || m.marks_obtained !== null,
    );
    if (entered.length === 0) {
      setError(new Error('Enter at least one mark (or mark a student absent/exempt) before saving.'));
      return;
    }
    void run(() => m4Api.saveMarks(id, entered), 'Marks saved as draft.');
  };

  const doWorkflow = (action: Exclude<PendingAction, null>) => {
    const fn =
      action === 'submit'
        ? () => m4Api.submitAssessment(id)
        : action === 'approve'
          ? () => m4Api.approveAssessment(id)
          : () => m4Api.publishAssessment(id);
    const msg =
      action === 'submit'
        ? 'Assessment submitted for approval.'
        : action === 'approve'
          ? 'Assessment approved.'
          : 'Marks published — now visible on report cards.';
    return run(fn, msg);
  };

  const submitCorrection = () => {
    if (!reason.trim()) {
      setError(new Error('A reason is required for a correction to published marks.'));
      return;
    }
    if (!dirty) {
      setError(new Error('No marks were changed — edit at least one mark before submitting a correction.'));
      return;
    }
    void run(async () => {
      await m4Api.correctMarks(id, reason.trim(), markInputs(true));
      setCorrecting(false);
      setReason('');
    }, 'Correction recorded as a new version.');
  };

  const loadVersions = async () => {
    setVersionsLoading(true);
    setVersionsError(null);
    try {
      setVersions(await m4Api.assessmentVersions(id));
    } catch (err) {
      setVersions(null);
      setVersionsError(
        err instanceof ApiError && err.status === 404
          ? 'Version history is not exposed by the backend for this assessment.'
          : err instanceof Error
            ? err.message
            : 'Could not load version history.',
      );
    } finally {
      setVersionsLoading(false);
    }
  };

  const workflowIndex = a ? WORKFLOW.indexOf(a.status as (typeof WORKFLOW)[number]) : -1;

  return (
    <Modal title={a ? a.title : 'Assessment'} onCancel={onClose}>
      {detail.loading ? <Loading label="Loading assessment…" /> : null}
      {detail.error ? <ErrorBanner error={detail.error} onRetry={detail.reload} /> : null}
      {error ? (
        <div className="mb-3">
          <ErrorBanner error={error} />
        </div>
      ) : null}
      {notice ? <SuccessBanner message={notice} /> : null}

      {a ? (
        <div className="space-y-4">
          <dl className="grid grid-cols-1 gap-x-4 gap-y-2 min-[480px]:grid-cols-2 text-sm sm:grid-cols-4">
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">Class</dt>
              <dd>{classLabel(a.grade, a.section)}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">Subject</dt>
              <dd>{a.subject ?? '—'}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">Term</dt>
              <dd>{a.term ?? '—'}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">Max marks</dt>
              <dd>{a.max_marks || '—'}</dd>
            </div>
          </dl>

          {a.return_remarks && a.status === 'draft' ? (
            <p className="rounded-md border border-gold/40 bg-accentSurface px-3 py-2 text-sm text-accentText">
              Returned for correction: {a.return_remarks}
            </p>
          ) : null}
          {a.publication_version ? (
            <p className="text-xs text-secondary">
              Published version {a.publication_version}
              {a.publication_version > 1 ? ' (includes corrections)' : ''}
            </p>
          ) : null}
          {/* Workflow stepper */}
          <ol className="flex flex-wrap items-center gap-1 text-xs" aria-label="Marks workflow status">
            {WORKFLOW.map((step, i) => (
              <li key={step} className="flex items-center gap-1">
                <span
                  className={`rounded-full border px-2 py-0.5 font-medium ${
                    i < workflowIndex
                      ? 'border-success/30 bg-success/10 text-success'
                      : i === workflowIndex
                        ? 'border-gold/50 bg-accentSurface text-accentText'
                        : 'border-outline bg-slate-50 text-secondary'
                  }`}
                  aria-current={i === workflowIndex ? 'step' : undefined}
                >
                  {step}
                </span>
                {i < WORKFLOW.length - 1 ? <span aria-hidden className="text-secondary">→</span> : null}
              </li>
            ))}
          </ol>

          {rows.length === 0 ? (
            <EmptyState message="No student roster returned for this assessment." />
          ) : (
            <>
              <p className="text-xs text-secondary" role="status">
                {rows.length - missing} of {rows.length} marks entered
                {missing > 0 ? ` · ${missing} missing` : ''}
                {invalid.length > 0 ? (
                  <span className="font-medium text-danger">
                    {' '}· {invalid.length} outside 0–{a.max_marks}
                  </span>
                ) : null}
                {dirty && editable ? ' · unsaved changes' : ''}
              </p>
              <div className="max-h-80 overflow-y-auto">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Student</th>
                      <th>Admission no.</th>
                      <th>Marks / {a.max_marks}</th>
                      <th>Absent / exempt</th>
                      <th>Grade</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r, i) => {
                      const n = Number(r.value);
                      const bad =
                        !r.absent && r.value !== '' && (!Number.isFinite(n) || n < 0 || n > a.max_marks);
                      return (
                        <tr key={r.student_id}>
                          <td className="font-medium text-ink">{r.display_name}</td>
                          <td>{r.admission_no ?? '—'}</td>
                          <td>
                            {editable ? (
                              <Input
                                type="number"
                                min={0}
                                max={a.max_marks}
                                step="any"
                                value={r.absent ? '' : r.value}
                                disabled={r.absent || r.exempt}
                                aria-label={`Marks for ${r.display_name}`}
                                aria-invalid={bad || undefined}
                                className={`w-24 ${bad ? 'border-danger' : ''}`}
                                onChange={(e) =>
                                  setRows((prev) =>
                                    prev.map((x, j) => (j === i ? { ...x, value: e.target.value } : x)),
                                  )
                                }
                              />
                            ) : r.exempt ? (
                              <span className="text-secondary">Exempt</span>
                            ) : r.absent ? (
                              <span className="text-secondary">Absent</span>
                            ) : (
                              (r.value || '—')
                            )}
                            {bad ? (
                              <span className="block text-xs text-danger">0–{a.max_marks} only</span>
                            ) : null}
                          </td>
                          <td>
                            {editable ? (
                              <span className="flex flex-wrap gap-x-3 gap-y-1">
                                <Checkbox
                                  label="Absent"
                                  checked={r.absent}
                                  onChange={(v) =>
                                    setRows((prev) =>
                                      prev.map((x, j) =>
                                        j === i
                                          ? { ...x, absent: v, exempt: v ? false : x.exempt, value: v ? '' : x.value }
                                          : x,
                                      ),
                                    )
                                  }
                                />
                                <Checkbox
                                  label="Exempt"
                                  checked={r.exempt}
                                  onChange={(v) =>
                                    setRows((prev) =>
                                      prev.map((x, j) =>
                                        j === i
                                          ? { ...x, exempt: v, absent: v ? false : x.absent, value: v ? '' : x.value }
                                          : x,
                                      ),
                                    )
                                  }
                                />
                              </span>
                            ) : r.absent ? (
                              'Absent'
                            ) : r.exempt ? (
                              'Exempt'
                            ) : (
                              '—'
                            )}
                          </td>
                          <td>{r.grade ?? '—'}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </>
          )}

          {correcting ? (
            <div className="space-y-2 rounded-md border border-gold/40 bg-accentSurface/50 px-3 py-3">
              <p className="text-sm font-medium text-accentText">
                Correcting published marks — changes are saved as a new version; the previous
                version is retained.
              </p>
              <Field label="Reason for correction (required)">
                <Textarea
                  rows={2}
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="e.g. Answer sheet re-checked; Q4 marks were added incorrectly."
                />
              </Field>
              <div className="flex gap-2">
                <Button onClick={submitCorrection} disabled={busy || invalid.length > 0}>
                  {busy ? 'Saving…' : 'Submit correction'}
                </Button>
                <Button
                  variant="secondary"
                  disabled={busy}
                  onClick={() => {
                    setCorrecting(false);
                    setReason('');
                    setRows(toRows(a));
                  }}
                >
                  Cancel correction
                </Button>
              </div>
            </div>
          ) : null}

          {/* Actions, gated by role + workflow state */}
          {canWrite ? (
            <div className="flex flex-wrap gap-2 border-t border-outline pt-3">
              {a.status === 'draft' ? (
                <>
                  <Button variant="secondary" onClick={saveMarks} disabled={busy || invalid.length > 0 || rows.length === 0}>
                    {busy ? 'Saving…' : 'Save draft marks'}
                  </Button>
                  <Button
                    onClick={() => setPending('submit')}
                    disabled={busy || invalid.length > 0 || dirty}
                    title={dirty ? 'Save draft marks before submitting' : undefined}
                  >
                    Submit for approval
                  </Button>
                  {dirty ? (
                    <span className="self-center text-xs text-secondary">
                      Save draft marks before submitting.
                    </span>
                  ) : null}
                </>
              ) : null}
              {a.status === 'submitted' ? (
                <Button onClick={() => setPending('approve')} disabled={busy}>
                  Approve
                </Button>
              ) : null}
              {a.status === 'approved' ? (
                <Button onClick={() => setPending('publish')} disabled={busy}>
                  Publish marks
                </Button>
              ) : null}
              {(a.status === 'submitted' || a.status === 'approved') && !returning ? (
                <Button variant="secondary" onClick={() => setReturning(true)} disabled={busy}>
                  Return to draft
                </Button>
              ) : null}
              {a.status === 'published' && !correcting ? (
                <Button variant="secondary" onClick={() => setCorrecting(true)} disabled={busy}>
                  Correct published marks
                </Button>
              ) : null}
              <Button variant="ghost" onClick={loadVersions} disabled={versionsLoading}>
                {versionsLoading ? 'Loading history…' : 'Version history'}
              </Button>
            </div>
          ) : (
            <div className="flex flex-wrap items-center gap-2 border-t border-outline pt-3">
              <p className="text-xs text-secondary">
                Read-only for your role — approval and publishing are School Admin actions.
              </p>
              <Button variant="ghost" onClick={loadVersions} disabled={versionsLoading}>
                {versionsLoading ? 'Loading history…' : 'Version history'}
              </Button>
            </div>
          )}

          {returning ? (
            <div className="space-y-2 rounded-md border border-gold/40 bg-accentSurface/50 px-3 py-3">
              <p className="text-sm font-medium text-accentText">
                Return to draft — marks become editable again. Remarks are required and shown to
                the teacher.
              </p>
              <Field label="Return remarks (required)">
                <Textarea
                  rows={2}
                  value={returnRemarks}
                  onChange={(e) => setReturnRemarks(e.target.value)}
                  placeholder="e.g. Two students marked absent were present — please re-check."
                />
              </Field>
              <div className="flex gap-2">
                <Button
                  disabled={busy || !returnRemarks.trim()}
                  onClick={() =>
                    void run(async () => {
                      await m4Api.returnAssessment(id, returnRemarks.trim());
                      setReturning(false);
                      setReturnRemarks('');
                    }, 'Assessment returned to draft.')
                  }
                >
                  {busy ? 'Returning…' : 'Return to draft'}
                </Button>
                <Button variant="secondary" disabled={busy} onClick={() => setReturning(false)}>
                  Cancel
                </Button>
              </div>
            </div>
          ) : null}
          {versionsError ? <p className="text-sm text-secondary">{versionsError}</p> : null}
          {versions ? (
            versions.length === 0 ? (
              <EmptyState message="No earlier versions — this is the first version of these marks." />
            ) : (
              <div className="overflow-x-auto">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Version</th>
                      <th>Status</th>
                      <th>Reason</th>
                      <th>Changed by</th>
                      <th>When</th>
                    </tr>
                  </thead>
                  <tbody>
                    {versions.map((v, i) => (
                      <tr key={v.id || i}>
                        <td>{v.version ?? i + 1}</td>
                        <td>{v.status ? <StatusPill status={v.status} /> : '—'}</td>
                        <td>{v.reason ?? v.summary ?? '—'}</td>
                        <td>{v.changed_by ?? '—'}</td>
                        <td>{fmtDateTimeKolkata(v.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
          ) : null}
        </div>
      ) : null}

      {pending ? (
        <ConfirmDialog
          title={
            pending === 'submit'
              ? 'Submit marks for approval?'
              : pending === 'approve'
                ? 'Approve these marks?'
                : 'Publish these marks?'
          }
          message={
            pending === 'submit'
              ? 'The marks grid will freeze for editing while it awaits approval.'
              : pending === 'approve'
                ? 'Approved marks can then be published. Students and guardians do not see them until publishing.'
                : 'Published marks become visible to students and guardians on report cards. Later changes need a correction with a reason.'
          }
          confirmLabel={pending === 'submit' ? 'Submit' : pending === 'approve' ? 'Approve' : 'Publish'}
          busy={busy}
          onConfirm={() => void doWorkflow(pending)}
          onCancel={() => setPending(null)}
        />
      ) : null}
    </Modal>
  );
}

function AssessmentForm({ onDone }: { onDone: (msg: string) => void }) {
  const lookups = useAcademicsLookups();
  const types = useAsync(() => m4Api.assessmentTypes(), []);
  const [form, setForm] = useState({
    title: '',
    section_id: '',
    subject_id: '',
    term_id: '',
    assessment_type_id: '',
    max_marks: '100',
    assessment_date: '',
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const max = Number(form.max_marks);
    if (!Number.isFinite(max) || max <= 0) {
      setError(new Error('Maximum marks must be a positive number.'));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await m4Api.createAssessment({
        title: form.title.trim(),
        section_id: form.section_id,
        subject_id: form.subject_id,
        assessment_type_id: form.assessment_type_id,
        term_id: form.term_id || undefined,
        max_marks: max,
        assessment_date: form.assessment_date || undefined,
      });
      onDone('Assessment created as draft — open it to enter marks.');
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card title="New assessment">
      <form onSubmit={onSubmit} className="space-y-3">
        {error ? <ErrorBanner error={error} /> : null}
        {types.error ? <ErrorBanner error={types.error} onRetry={types.reload} /> : null}
        <Field label="Title">
          <Input
            required
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            placeholder="e.g. Unit Test 2 — Mathematics"
          />
        </Field>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <Field label="Section">
            <Select required value={form.section_id} onChange={(e) => setForm({ ...form, section_id: e.target.value })}>
              <option value="">Select section…</option>
              {(lookups.data?.sections ?? []).map((s) => (
                <option key={s.id} value={s.id}>
                  {lookups.data?.sectionLabel(s)}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Subject">
            <Select required value={form.subject_id} onChange={(e) => setForm({ ...form, subject_id: e.target.value })}>
              <option value="">Select subject…</option>
              {(lookups.data?.subjects ?? []).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Term">
            <Select value={form.term_id} onChange={(e) => setForm({ ...form, term_id: e.target.value })}>
              <option value="">No term</option>
              {(lookups.data?.terms ?? []).map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Assessment type">
            <Select
              required
              value={form.assessment_type_id}
              onChange={(e) => setForm({ ...form, assessment_type_id: e.target.value })}
            >
              <option value="">
                {types.loading ? 'Loading types…' : 'Select type…'}
              </option>
              {(types.data ?? []).map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                  {t.is_demo ? ' (demo)' : ''}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Maximum marks">
            <Input
              required
              type="number"
              min={1}
              step="any"
              value={form.max_marks}
              onChange={(e) => setForm({ ...form, max_marks: e.target.value })}
            />
          </Field>
          <Field label="Assessment date">
            <Input
              type="date"
              value={form.assessment_date}
              onChange={(e) => setForm({ ...form, assessment_date: e.target.value })}
            />
          </Field>
        </div>
        <Button type="submit" disabled={busy}>
          {busy ? 'Creating…' : 'Create assessment'}
        </Button>
      </form>
    </Card>
  );
}


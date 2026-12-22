import { useRef, useState } from 'react';
import { api } from '../lib/api';
import { roleLabel, useAuth } from '../lib/auth';
import type { ImportResult } from '../lib/types';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Field,
  PageHeader,
  ReadOnlyNote,
  StatusPill,
  Textarea,
} from '../components/ui';

const SAMPLE_CSV = `admission_no,display_name,identifier,grade_name,section_name,guardian_identifier,relationship
MSD-2001,Demo Student One,student.one@demo.msd,VIII,A,guardian@demo.msd,mother
MSD-2002,Demo Student Two,student.two@demo.msd,V,B,,`;

export function ImportPage() {
  const { user, canWrite } = useAuth();
  const [csvText, setCsvText] = useState('');
  const [dryRun, setDryRun] = useState<ImportResult | null>(null);
  const [commitResult, setCommitResult] = useState<ImportResult | null>(null);
  const [busy, setBusy] = useState<'dry' | 'commit' | null>(null);
  const [error, setError] = useState<unknown>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const onFile = async (file: File | undefined) => {
    if (!file) return;
    const text = await file.text();
    setCsvText(text);
    setDryRun(null);
    setCommitResult(null);
    setError(null);
  };

  const runDryRun = async () => {
    setBusy('dry');
    setError(null);
    setCommitResult(null);
    try {
      const res = await api.post<ImportResult>('/admin/imports/students/dry-run', {
        csv_text: csvText,
      });
      setDryRun(res);
    } catch (err) {
      setError(err);
      setDryRun(null);
    } finally {
      setBusy(null);
    }
  };

  const runCommit = async () => {
    setBusy('commit');
    setError(null);
    try {
      const res = await api.post<ImportResult>('/admin/imports/students/commit', {
        csv_text: csvText,
      });
      setCommitResult(res);
      setDryRun(res);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };

  const result = commitResult ?? dryRun;

  return (
    <div>
      <PageHeader
        title="CSV Import — Students"
        subtitle="Paste or upload a CSV, dry-run it, then commit. Only “ok” rows are created; existing records are never overwritten."
      />
      {!canWrite && user ? <ReadOnlyNote role={roleLabel(user.active_role)} /> : null}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3" aria-busy={busy !== null}>
        <div className="lg:col-span-2">
          <Card title="CSV data">
            <Field
              label="Paste CSV"
              hint="Header: admission_no,display_name,identifier,grade_name,section_name,guardian_identifier,relationship — the last two columns are optional; a named guardian must already exist."
            >
              <Textarea
                rows={12}
                value={csvText}
                onChange={(e) => {
                  setCsvText(e.target.value);
                  setDryRun(null);
                  setCommitResult(null);
                }}
                placeholder={SAMPLE_CSV}
                disabled={!canWrite}
                spellCheck={false}
              />
            </Field>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <input
                ref={fileRef}
                type="file"
                accept=".csv,text/csv,text/plain"
                className="hidden"
                aria-label="Upload a CSV file"
                tabIndex={-1}
                onChange={(e) => onFile(e.target.files?.[0])}
              />
              <Button
                variant="secondary"
                onClick={() => fileRef.current?.click()}
                disabled={!canWrite}
              >
                Upload .csv file
              </Button>
              <Button
                variant="ghost"
                onClick={() => {
                  setCsvText(SAMPLE_CSV);
                  setDryRun(null);
                  setCommitResult(null);
                }}
                disabled={!canWrite}
              >
                Load sample
              </Button>
              <span className="mx-1 hidden h-6 w-px bg-outline sm:block" aria-hidden />
              <Button
                variant="secondary"
                onClick={runDryRun}
                disabled={!canWrite || busy !== null || !csvText.trim()}
              >
                {busy === 'dry' ? 'Checking…' : 'Dry run (no writes)'}
              </Button>
              <Button
                onClick={runCommit}
                disabled={!canWrite || busy !== null || !dryRun || dryRun.summary.ok === 0}
                title={
                  !dryRun
                    ? 'Run a dry run first'
                    : dryRun.summary.ok === 0
                      ? 'No ok rows to create'
                      : undefined
                }
              >
                {busy === 'commit' ? 'Importing…' : 'Commit import'}
              </Button>
            </div>
            {!canWrite ? (
              <p className="mt-2 text-xs text-secondary">
                Import is disabled for your read-only role.
              </p>
            ) : !dryRun ? (
              <p className="mt-2 text-xs text-secondary">
                Commit unlocks after a dry run of the current CSV text. Editing the CSV resets it.
              </p>
            ) : null}
            {error ? (
              <div className="mt-3">
                <ErrorBanner error={error} />
              </div>
            ) : null}
          </Card>
        </div>

        <Card title="How it works">
          <ol className="list-inside list-decimal space-y-2 text-sm text-secondary">
            <li>Paste or upload the CSV (synthetic/demo data only in this build).</li>
            <li>
              <strong className="text-ink">Dry run</strong> validates every row and writes nothing.
            </li>
            <li>
              <strong className="text-ink">Commit</strong> creates only the “ok” rows. Duplicates
              and errors are skipped, never overwritten.
            </li>
            <li>
              Re-importing the same CSV is safe: it creates <strong className="text-ink">0 new</strong>{' '}
              students (idempotent).
            </li>
          </ol>
          <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-secondary">Sample</p>
          <pre className="mt-1 overflow-x-auto rounded bg-slate-50 p-2 font-mono text-[11px] leading-relaxed text-ink">
            {SAMPLE_CSV}
          </pre>
        </Card>
      </div>

      {result ? (
        <div className="mt-4">
          <Card title={commitResult ? 'Import result' : 'Dry-run result'}>
            <div className="mb-4 flex flex-wrap gap-2 text-sm">
              <SummaryChip label="Total" value={result.summary.total} />
              <SummaryChip label="OK" value={result.summary.ok} tone="success" />
              <SummaryChip label="Duplicates" value={result.summary.duplicates} tone="warn" />
              <SummaryChip label="Errors" value={result.summary.errors} tone="danger" />
              {commitResult ? (
                <>
                  <SummaryChip label="Created" value={commitResult.created ?? 0} tone="success" />
                  <SummaryChip label="Skipped" value={commitResult.skipped ?? 0} tone="warn" />
                </>
              ) : null}
            </div>
            {commitResult ? (
              <p className="mb-4 rounded-md border border-success/30 bg-success/5 px-3 py-2 text-sm text-success">
                Import committed: {commitResult.created ?? 0} created, {commitResult.skipped ?? 0}{' '}
                skipped. Running commit again on the same CSV will create 0 new students.
              </p>
            ) : null}
            {result.rows.length === 0 ? (
              <EmptyState message="No data rows found in this CSV." />
            ) : (
              <div className="overflow-x-auto">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th scope="col">Row</th>
                      <th scope="col">Status</th>
                      <th scope="col">Student</th>
                      <th scope="col">Admission / Identifier</th>
                      <th scope="col">Grade / Section</th>
                      <th scope="col">Errors</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.rows.map((row) => (
                      <tr key={row.row_number}>
                        <td>{row.row_number}</td>
                        <td>
                          <StatusPill status={row.status} />
                        </td>
                        <td className="font-medium">{String(row.data?.display_name ?? '—')}</td>
                        <td className="font-mono text-[13px]">
                          {String(row.data?.admission_no ?? '—')}
                          <span className="block text-xs text-secondary">
                            {String(row.data?.identifier ?? '')}
                          </span>
                        </td>
                        <td>
                          {[row.data?.grade_name, row.data?.section_name]
                            .filter(Boolean)
                            .map(String)
                            .join('-') || '—'}
                        </td>
                        <td className="text-danger">
                          {row.errors?.length ? row.errors.join('; ') : <span className="text-secondary">—</span>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      ) : null}
    </div>
  );
}

function SummaryChip({
  label,
  value,
  tone,
}: {
  label: string;
  value: number;
  tone?: 'success' | 'warn' | 'danger';
}) {
  const cls =
    tone === 'success'
      ? 'border-success/30 bg-success/5 text-success'
      : tone === 'warn'
        ? 'border-gold/40 bg-accentSurface text-accentText'
        : tone === 'danger'
          ? 'border-danger/30 bg-danger/5 text-danger'
          : 'border-outline bg-slate-50 text-ink';
  return (
    <span className={`rounded-md border px-3 py-1.5 ${cls}`}>
      {label}: <strong>{value}</strong>
    </span>
  );
}

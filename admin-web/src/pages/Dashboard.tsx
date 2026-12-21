import { api } from '../lib/api';
import { useAsync } from '../lib/hooks';
import type { DashboardData } from '../lib/types';
import { Card, ErrorBanner, Loading, PageHeader, StatusPill } from '../components/ui';

export function DashboardPage() {
  const { data, loading, error, reload } = useAsync(
    () => api.get<DashboardData>('/admin/dashboard'),
    [],
  );

  const cards: { label: string; value: number | undefined; hint: string }[] = [
    { label: 'Students', value: data?.students, hint: 'Enrolled student records' },
    { label: 'Guardians', value: data?.guardians, hint: 'Guardian accounts' },
    { label: 'Staff', value: data?.staff, hint: 'Teachers & office staff' },
    { label: 'Sections', value: data?.sections, hint: 'Class sections' },
    { label: 'Subjects', value: data?.subjects, hint: 'Subjects offered' },
    { label: 'Pending invites', value: data?.pending_invites, hint: 'Accounts awaiting activation' },
  ];

  return (
    <div>
      <PageHeader title="Dashboard" subtitle="Live counts from the backend (synthetic demo data)." />
      {loading ? <Loading label="Loading dashboard…" /> : null}
      {error ? <ErrorBanner error={error} onRetry={reload} /> : null}
      {data ? (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
            {cards.map((c) => (
              <div key={c.label} className="rounded-lg border border-outline bg-white p-4 shadow-sm">
                <p className="text-xs font-semibold uppercase tracking-wide text-secondary">{c.label}</p>
                <p className="mt-1 text-3xl font-semibold text-navy">{c.value ?? '—'}</p>
                <p className="mt-1 text-xs text-secondary">{c.hint}</p>
              </div>
            ))}
          </div>
          <div className="mt-4">
            <Card title="Timetable">
              <div className="flex flex-wrap items-center gap-3 text-sm">
                <span className="text-secondary">Status</span>
                <StatusPill status={data.timetable?.status} />
                <span className="text-secondary">Version</span>
                <span className="font-semibold text-ink">{data.timetable?.version ?? '—'}</span>
              </div>
            </Card>
          </div>
        </>
      ) : null}
    </div>
  );
}

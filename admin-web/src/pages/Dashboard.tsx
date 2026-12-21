import { fmtDateKolkata, fmtDateTimeKolkata, m3Api } from '../lib/api';
import { useAsync } from '../lib/hooks';
import type { AdminPage } from '../lib/types';
import { Card, EmptyState, ErrorBanner, Loading, PageHeader, StatusPill } from '../components/ui';

interface DashCard {
  label: string;
  value: string;
  hint: string;
  page?: AdminPage;
}

export function DashboardPage({ onNavigate }: { onNavigate: (page: AdminPage) => void }) {
  // GET /dashboard: role-shaped. Admin/principal get M2 counts + M3
  // attendance/notices/calendar aggregates; accounts gets a minimal shape
  // (students/sections, no attendance) — cards render only for data present.
  const { data, loading, error, reload } = useAsync(() => m3Api.dashboard(), []);

  const cards: DashCard[] = [];
  if (data) {
    if (data.students !== undefined)
      cards.push({ label: 'Students', value: String(data.students), hint: 'Enrolled student records', page: 'students' });
    if (data.guardians !== undefined)
      cards.push({ label: 'Guardians', value: String(data.guardians), hint: 'Guardian accounts', page: 'guardians' });
    if (data.staff !== undefined)
      cards.push({ label: 'Staff', value: String(data.staff), hint: 'Teachers & office staff', page: 'staff' });
    if (data.sections !== undefined)
      cards.push({ label: 'Sections', value: String(data.sections), hint: 'Class sections', page: 'academics' });
    if (data.subjects !== undefined)
      cards.push({ label: 'Subjects', value: String(data.subjects), hint: 'Subjects offered', page: 'academics' });
    if (data.pending_invites !== undefined)
      cards.push({ label: 'Pending invites', value: String(data.pending_invites), hint: 'Accounts awaiting activation', page: 'students' });
    if (data.attendance_today)
      cards.push({
        label: 'Attendance today',
        value: `${data.attendance_today.submitted_or_locked} of ${data.attendance_today.sections} submitted`,
        hint:
          data.attendance_today.pending > 0
            ? `${data.attendance_today.pending} section(s) still pending (${data.attendance_today.draft} draft, ${data.attendance_today.not_started} not started)`
            : 'All section registers submitted or locked',
        page: 'attendance',
      });
    if (data.notices)
      cards.push({
        label: 'Notices',
        value: `${data.notices.published} published`,
        hint: data.notices.drafts > 0 ? `${data.notices.drafts} draft(s) not yet published` : 'No drafts waiting',
        page: 'notices',
      });
    if (data.upcoming_events_count !== undefined)
      cards.push({
        label: 'Upcoming events',
        value: String(data.upcoming_events_count),
        hint: 'Soonest upcoming events (up to 3 listed below)',
        page: 'calendar',
      });
  }

  return (
    <div>
      <PageHeader
        title="Dashboard"
        subtitle={`Live counts from the backend (synthetic demo data)${data ? ` · ${data.date}` : ''}. Click a card to open its page.`}
      />
      {loading ? <Loading label="Loading dashboard…" /> : null}
      {error ? <ErrorBanner error={error} onRetry={reload} /> : null}
      {data ? (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
            {cards.map((c) =>
              c.page ? (
                <button
                  key={c.label}
                  onClick={() => onNavigate(c.page as AdminPage)}
                  className="rounded-lg border border-outline bg-white p-4 text-left shadow-sm transition hover:border-gold/60 hover:bg-accentSurface/40"
                  aria-label={`${c.label}: ${c.value}. Open ${c.label} page`}
                >
                  <p className="text-xs font-semibold uppercase tracking-wide text-secondary">{c.label}</p>
                  <p className="mt-1 text-2xl font-semibold text-navy">{c.value}</p>
                  <p className="mt-1 text-xs text-secondary">{c.hint}</p>
                </button>
              ) : (
                <div key={c.label} className="rounded-lg border border-outline bg-white p-4 shadow-sm">
                  <p className="text-xs font-semibold uppercase tracking-wide text-secondary">{c.label}</p>
                  <p className="mt-1 text-2xl font-semibold text-navy">{c.value}</p>
                  <p className="mt-1 text-xs text-secondary">{c.hint}</p>
                </div>
              ),
            )}
          </div>

          <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card
              title="Latest notices"
              actions={
                <button className="text-sm font-medium text-accentText hover:underline" onClick={() => onNavigate('notices')}>
                  Open Notices →
                </button>
              }
            >
              {data.latest_notices.length === 0 ? (
                <EmptyState message="No published notices visible to your role." />
              ) : (
                <ul className="space-y-3">
                  {data.latest_notices.map((n) => (
                    <li key={n.id}>
                      <button className="text-left" onClick={() => onNavigate('notices')}>
                        <span className="font-medium text-ink hover:text-accentText">
                          {n.pinned ? '📌 ' : ''}
                          {n.title}
                        </span>
                        <span className="block text-xs text-secondary">
                          {n.audience_label ?? n.audience_type} ·{' '}
                          {fmtDateTimeKolkata(n.publish_at ?? n.published_at)}
                          {n.requires_ack ? ' · acknowledgement required' : ''}
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card
              title="Upcoming events"
              actions={
                <button className="text-sm font-medium text-accentText hover:underline" onClick={() => onNavigate('calendar')}>
                  Open Calendar →
                </button>
              }
            >
              {data.upcoming_events.length === 0 ? (
                <EmptyState message="No upcoming events visible to your role." />
              ) : (
                <ul className="space-y-3">
                  {data.upcoming_events.map((e) => (
                    <li key={e.id}>
                      <button className="text-left" onClick={() => onNavigate('calendar')}>
                        <span className="font-medium text-ink hover:text-accentText">{e.title}</span>
                        <span className="block text-xs text-secondary">
                          {e.all_day
                            ? `${fmtDateKolkata(e.starts_at)} · all day`
                            : fmtDateTimeKolkata(e.starts_at)}
                          {e.location ? ` · ${e.location}` : ''} ·{' '}
                          {e.audience_label ?? e.audience_type}
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>

          {data.timetable ? (
            <div className="mt-4">
              <Card
                title="Timetable"
                actions={
                  <button className="text-sm font-medium text-accentText hover:underline" onClick={() => onNavigate('timetable')}>
                    Open Timetable →
                  </button>
                }
              >
                <div className="flex flex-wrap items-center gap-3 text-sm">
                  <span className="text-secondary">Status</span>
                  <StatusPill status={data.timetable.status} />
                  <span className="text-secondary">Version</span>
                  <span className="font-semibold text-ink">{data.timetable.version ?? '—'}</span>
                </div>
              </Card>
            </div>
          ) : null}
        </>
      ) : null}
    </div>
  );
}

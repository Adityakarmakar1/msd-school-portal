import { useState } from 'react';
import { ApiError, api } from '../lib/api';
import { roleLabel, useAuth } from '../lib/auth';
import { useAsync } from '../lib/hooks';
import type { AuditEvent } from '../lib/types';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Field,
  Loading,
  PageHeader,
  Select,
} from '../components/ui';

export function AuditPage() {
  const { user } = useAuth();
  const [limit, setLimit] = useState('50');

  const audit = useAsync(
    () => api.get<{ events: AuditEvent[] }>(`/admin/audit?limit=${limit}`),
    [limit],
  );

  const forbidden = audit.error instanceof ApiError && audit.error.status === 403;

  return (
    <div>
      <PageHeader
        title="Audit Log"
        subtitle="Recent administrative actions (School Admin and Principal only)."
        actions={
          <div className="w-40">
            <Field label="Show">
              <Select value={limit} onChange={(e) => setLimit(e.target.value)}>
                <option value="25">Latest 25</option>
                <option value="50">Latest 50</option>
                <option value="100">Latest 100</option>
                <option value="200">Latest 200</option>
              </Select>
            </Field>
          </div>
        }
      />
      <Card>
        {audit.loading ? <Loading label="Loading audit events…" /> : null}
        {forbidden ? (
          <div className="py-8 text-center">
            <p className="text-sm font-medium text-ink">Audit log is not available for your role.</p>
            <p className="mt-1 text-sm text-secondary">
              You are signed in as {user ? roleLabel(user.active_role) : '—'}. Only School Admin and
              Principal can view the audit log; this is expected, not an error in your account.
            </p>
          </div>
        ) : audit.error ? (
          <ErrorBanner error={audit.error} onRetry={audit.reload} />
        ) : null}
        {audit.data && audit.data.events.length === 0 ? (
          <EmptyState message="No audit events recorded yet." />
        ) : null}
        {audit.data && audit.data.events.length > 0 ? (
          <>
            <div className="overflow-x-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Time</th>
                    <th scope="col">Actor</th>
                    <th scope="col">Action</th>
                    <th scope="col">Target</th>
                  </tr>
                </thead>
                <tbody>
                  {audit.data.events.map((ev) => (
                    <tr key={ev.id}>
                      <td className="whitespace-nowrap text-secondary">
                        {new Date(ev.created_at).toLocaleString()}
                      </td>
                      <td className="font-medium">{ev.actor}</td>
                      <td>
                        <code className="font-mono text-[13px]">{ev.action}</code>
                      </td>
                      <td className="text-secondary">
                        {[ev.target_type, ev.target_id].filter(Boolean).join(' · ') || '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-3 text-right">
              <Button variant="ghost" onClick={audit.reload}>
                Refresh
              </Button>
            </div>
          </>
        ) : null}
      </Card>
    </div>
  );
}

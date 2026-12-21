import { useState, type FormEvent } from 'react';
import { fmtDateTimeKolkata, m3Api } from '../lib/api';
import { roleLabel, useAuth } from '../lib/auth';
import { useAsync } from '../lib/hooks';
import type { Notice, NoticePayload } from '../lib/types';
import { AudiencePicker, audienceError, type AudienceValue } from '../components/AudiencePicker';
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
  PageHeader,
  ReadOnlyNote,
  Select,
  StatusPill,
  SuccessBanner,
  Textarea,
} from '../components/ui';

interface NoticeForm {
  title: string;
  body: string;
  category: string;
  audience: AudienceValue;
  pinned: boolean;
  requires_ack: boolean;
  publish_at: string; // datetime-local value, '' = publish immediately
  expires_at: string;
}

const EMPTY_FORM: NoticeForm = {
  title: '',
  body: '',
  category: 'general',
  audience: { audience_type: 'whole_school', audience_ref: null },
  pinned: false,
  requires_ack: false,
  publish_at: '',
  expires_at: '',
};

/** ISO instant -> value for <input type="datetime-local"> in local time. */
function toLocalInput(iso: string | null): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function formFromNotice(n: Notice): NoticeForm {
  return {
    title: n.title,
    body: n.body ?? '',
    category: n.category,
    audience: { audience_type: n.audience_type, audience_ref: n.audience_ref },
    pinned: n.pinned,
    requires_ack: n.requires_ack,
    publish_at: toLocalInput(n.publish_at),
    expires_at: toLocalInput(n.expires_at),
  };
}

function toPayload(form: NoticeForm): NoticePayload {
  return {
    title: form.title.trim(),
    body: form.body.trim() || undefined,
    category: form.category.trim() || 'general',
    audience_type: form.audience.audience_type,
    audience_ref:
      form.audience.audience_type === 'whole_school' ? null : form.audience.audience_ref,
    pinned: form.pinned,
    requires_ack: form.requires_ack,
    publish_at: form.publish_at ? new Date(form.publish_at).toISOString() : null,
    expires_at: form.expires_at ? new Date(form.expires_at).toISOString() : null,
  };
}

export function NoticesPage() {
  const { user, canWrite } = useAuth();
  const isAccounts = user?.active_role === 'accounts';
  const [statusFilter, setStatusFilter] = useState('');
  const [form, setForm] = useState<NoticeForm>(EMPTY_FORM);
  const [editing, setEditing] = useState<Notice | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<unknown>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<{ kind: 'publish' | 'delete'; notice: Notice } | null>(
    null,
  );

  // Admin/principal see every notice incl. drafts; accounts only its own
  // audience-visible inbox (the admin list is 403 for that role).
  const list = useAsync(
    () =>
      isAccounts
        ? m3Api.noticeInbox().then((r) => r.notices)
        : m3Api.adminNotices(statusFilter || undefined).then((r) => r.notices),
    [isAccounts, statusFilter],
  );

  const resetForm = () => {
    setForm(EMPTY_FORM);
    setEditing(null);
    setFormError(null);
  };

  const validate = (): string | null => {
    if (!form.title.trim()) return 'A title is required.';
    const aud = audienceError(form.audience);
    if (aud) return aud;
    if (
      form.publish_at &&
      form.expires_at &&
      new Date(form.expires_at) <= new Date(form.publish_at)
    ) {
      return 'Expiry must be after the publish time.';
    }
    return null;
  };

  const save = async (publish: boolean) => {
    const problem = validate();
    if (problem) {
      setFormError(new Error(problem));
      return;
    }
    setBusy(true);
    setFormError(null);
    setSuccess(null);
    try {
      const payload = toPayload(form);
      if (editing) {
        await m3Api.updateNotice(editing.id, payload);
        if (publish) await m3Api.publishNotice(editing.id);
        setSuccess(
          publish
            ? `Notice “${payload.title}” saved and published.`
            : `Draft “${payload.title}” saved.`,
        );
      } else {
        await m3Api.createNotice({ ...payload, publish });
        setSuccess(
          publish
            ? `Notice “${payload.title}” published.`
            : `Draft “${payload.title}” created.`,
        );
      }
      resetForm();
      list.reload();
    } catch (err) {
      setFormError(err);
    } finally {
      setBusy(false);
    }
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    void save(false);
  };

  const runConfirm = async () => {
    if (!confirm) return;
    setBusy(true);
    setFormError(null);
    setSuccess(null);
    try {
      if (confirm.kind === 'publish') {
        await m3Api.publishNotice(confirm.notice.id);
        setSuccess(`Notice “${confirm.notice.title}” published.`);
      } else {
        await m3Api.deleteNotice(confirm.notice.id);
        setSuccess(`Draft “${confirm.notice.title}” deleted.`);
        if (editing?.id === confirm.notice.id) resetForm();
      }
      setConfirm(null);
      list.reload();
    } catch (err) {
      setFormError(err);
      setConfirm(null);
    } finally {
      setBusy(false);
    }
  };

  const notices = list.data ?? [];

  return (
    <div>
      <PageHeader
        title="Notices"
        subtitle={
          isAccounts
            ? 'Published notices visible to the Accounts role (whole-school and staff notices).'
            : 'All notices including drafts, scheduled and expired. Publishing notifies the audience in the app (push/SMS are not enabled).'
        }
        actions={
          !isAccounts ? (
            <Field label="Status">
              <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
                <option value="">All</option>
                <option value="draft">Drafts</option>
                <option value="published">Published</option>
              </Select>
            </Field>
          ) : undefined
        }
      />
      {!canWrite && user ? <ReadOnlyNote role={roleLabel(user.active_role)} /> : null}
      {success ? <SuccessBanner message={success} /> : null}
      {formError && !canWrite ? (
        <div className="mb-4">
          <ErrorBanner error={formError} />
        </div>
      ) : null}

      <div className={canWrite ? 'grid grid-cols-1 gap-4 lg:grid-cols-3' : ''}>
        <div className={canWrite ? 'lg:col-span-2' : ''}>
          <Card title={isAccounts ? 'Your notices' : 'All notices'}>
            {list.loading ? <Loading label="Loading notices…" /> : null}
            {list.error ? <ErrorBanner error={list.error} onRetry={list.reload} /> : null}
            {list.data && notices.length === 0 ? (
              <EmptyState
                message={
                  isAccounts
                    ? 'No published notices are visible to your role right now.'
                    : 'No notices match this filter yet.'
                }
              />
            ) : null}
            {notices.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th scope="col">Notice</th>
                      <th scope="col">Audience</th>
                      <th scope="col">Status</th>
                      <th scope="col">Publish</th>
                      <th scope="col">Expires</th>
                      <th scope="col">
                        <span className="sr-only">Actions</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {notices.map((n) => (
                      <tr key={n.id}>
                        <td>
                          <button
                            className="text-left font-medium text-ink hover:text-accentText"
                            onClick={() => setExpanded(expanded === n.id ? null : n.id)}
                            aria-expanded={expanded === n.id}
                          >
                            {n.pinned ? '📌 ' : ''}
                            {n.title}
                          </button>
                          <p className="text-xs text-secondary">
                            {n.category}
                            {n.author ? ` · by ${n.author}` : ''}
                            {n.requires_ack ? ' · acknowledgement required' : ''}
                          </p>
                          {expanded === n.id ? (
                            <p className="mt-2 max-w-xl whitespace-pre-wrap text-sm text-ink">
                              {n.body || <span className="text-secondary">(no body text)</span>}
                            </p>
                          ) : null}
                        </td>
                        <td>{n.audience_label ?? n.audience_type.replace(/_/g, ' ')}</td>
                        <td>
                          <StatusPill status={n.status} />
                          {n.is_scheduled ? (
                            <span className="ml-1">
                              <StatusPill status="scheduled" />
                            </span>
                          ) : null}
                          {n.is_expired ? (
                            <span className="ml-1">
                              <StatusPill status="expired" />
                            </span>
                          ) : null}
                        </td>
                        <td className="whitespace-nowrap text-secondary">
                          {fmtDateTimeKolkata(n.publish_at ?? n.published_at)}
                        </td>
                        <td className="whitespace-nowrap text-secondary">
                          {fmtDateTimeKolkata(n.expires_at)}
                        </td>
                        <td>
                          <div className="flex flex-wrap justify-end gap-1">
                            {n.status === 'draft' ? (
                              <>
                                <Button
                                  variant="ghost"
                                  disabled={!canWrite || busy}
                                  title={
                                    canWrite
                                      ? undefined
                                      : 'Only a School Admin can edit notices'
                                  }
                                  onClick={() => {
                                    setEditing(n);
                                    setForm(formFromNotice(n));
                                    setFormError(null);
                                    setSuccess(null);
                                  }}
                                >
                                  Edit
                                </Button>
                                <Button
                                  variant="ghost"
                                  disabled={!canWrite || busy}
                                  title={
                                    canWrite
                                      ? undefined
                                      : 'Only a School Admin can publish notices'
                                  }
                                  onClick={() => setConfirm({ kind: 'publish', notice: n })}
                                >
                                  Publish
                                </Button>
                                <Button
                                  variant="ghost"
                                  disabled={!canWrite || busy}
                                  title={
                                    canWrite
                                      ? undefined
                                      : 'Only a School Admin can delete notices'
                                  }
                                  onClick={() => setConfirm({ kind: 'delete', notice: n })}
                                >
                                  Delete
                                </Button>
                              </>
                            ) : (
                              <span
                                className="text-xs text-secondary"
                                title="Published notices cannot be edited or deleted"
                              >
                                Published — locked
                              </span>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
          </Card>
        </div>

        {canWrite ? (
          <Card title={editing ? 'Edit draft notice' : 'New notice'}>
            <form onSubmit={onSubmit} className="space-y-3">
              <Field label="Title *">
                <Input
                  value={form.title}
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                  required
                  placeholder="e.g. Parent–teacher meeting on Saturday"
                />
              </Field>
              <Field label="Body">
                <Textarea
                  value={form.body}
                  onChange={(e) => setForm({ ...form, body: e.target.value })}
                  rows={5}
                  className="font-sans"
                  placeholder="Notice text shown in the app…"
                />
              </Field>
              <Field label="Category">
                <Input
                  value={form.category}
                  onChange={(e) => setForm({ ...form, category: e.target.value })}
                  list="notice-categories"
                  placeholder="general"
                />
                <datalist id="notice-categories">
                  <option value="general" />
                  <option value="exam" />
                  <option value="academic" />
                  <option value="event" />
                </datalist>
              </Field>
              <AudiencePicker
                value={form.audience}
                onChange={(audience) => setForm({ ...form, audience })}
              />
              <Field
                label="Publish at (optional)"
                hint="Leave empty to publish immediately. A future time schedules visibility; no alert is sent at that time yet."
              >
                <Input
                  type="datetime-local"
                  value={form.publish_at}
                  onChange={(e) => setForm({ ...form, publish_at: e.target.value })}
                />
              </Field>
              <Field label="Expires at (optional)">
                <Input
                  type="datetime-local"
                  value={form.expires_at}
                  onChange={(e) => setForm({ ...form, expires_at: e.target.value })}
                />
              </Field>
              <div className="flex flex-wrap gap-4">
                <Checkbox
                  label="Pinned"
                  checked={form.pinned}
                  onChange={(v) => setForm({ ...form, pinned: v })}
                />
                <Checkbox
                  label="Requires acknowledgement"
                  checked={form.requires_ack}
                  onChange={(v) => setForm({ ...form, requires_ack: v })}
                />
              </div>
              {formError ? <ErrorBanner error={formError} /> : null}
              <div className="flex flex-wrap gap-2">
                <Button type="submit" variant="secondary" disabled={busy} className="flex-1">
                  {busy ? 'Saving…' : editing ? 'Save draft' : 'Save as draft'}
                </Button>
                <Button
                  type="button"
                  disabled={busy}
                  className="flex-1"
                  onClick={() => void save(true)}
                >
                  {busy ? 'Publishing…' : 'Publish now'}
                </Button>
              </div>
              {editing ? (
                <Button type="button" variant="ghost" className="w-full" onClick={resetForm}>
                  Cancel editing
                </Button>
              ) : null}
            </form>
          </Card>
        ) : null}
      </div>

      {confirm ? (
        <ConfirmDialog
          title={
            confirm.kind === 'publish'
              ? `Publish “${confirm.notice.title}”?`
              : `Delete draft “${confirm.notice.title}”?`
          }
          message={
            confirm.kind === 'publish'
              ? `The notice becomes visible to ${confirm.notice.audience_label ?? 'its audience'} and an in-app alert is created for them. Published notices cannot be edited or deleted.`
              : 'This draft will be permanently deleted. Published notices cannot be deleted.'
          }
          confirmLabel={confirm.kind === 'publish' ? 'Publish notice' : 'Delete draft'}
          busy={busy}
          onCancel={() => setConfirm(null)}
          onConfirm={() => void runConfirm()}
        />
      ) : null}
    </div>
  );
}

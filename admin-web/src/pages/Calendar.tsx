import { useState, type FormEvent } from 'react';
import { fmtDateKolkata, fmtDateTimeKolkata, m3Api, todayKolkata } from '../lib/api';
import { roleLabel, useAuth } from '../lib/auth';
import { useAsync } from '../lib/hooks';
import type { CalendarEvent, CalendarEventPayload } from '../lib/types';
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

/* Date helpers — all-day events use Kolkata day bounds (+05:30), per contract. */

function addDays(dateStr: string, days: number): string {
  const d = new Date(`${dateStr}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

function kolkataDateOf(iso: string): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date(iso));
}

function toLocalInput(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

interface EventForm {
  title: string;
  description: string;
  category: string;
  all_day: boolean;
  start: string; // date (all-day) or datetime-local
  end: string; // inclusive date (all-day) or datetime-local
  location: string;
  audience: AudienceValue;
  status: 'draft' | 'published';
}

function emptyForm(): EventForm {
  const today = todayKolkata();
  return {
    title: '',
    description: '',
    category: 'general',
    all_day: true,
    start: today,
    end: today,
    location: '',
    audience: { audience_type: 'whole_school', audience_ref: null },
    status: 'published',
  };
}

function formFromEvent(e: CalendarEvent): EventForm {
  return {
    title: e.title,
    description: e.description ?? '',
    category: e.category,
    all_day: e.all_day,
    start: e.all_day ? kolkataDateOf(e.starts_at) : toLocalInput(e.starts_at),
    // Stored end is the exclusive next-midnight bound; show the inclusive day.
    end: e.all_day ? addDays(kolkataDateOf(e.ends_at), -1) : toLocalInput(e.ends_at),
    location: e.location ?? '',
    audience: { audience_type: e.audience_type, audience_ref: e.audience_ref },
    status: e.status,
  };
}

function toPayload(form: EventForm): CalendarEventPayload {
  return {
    title: form.title.trim(),
    description: form.description.trim() || null,
    category: form.category.trim() || 'general',
    starts_at: form.all_day
      ? `${form.start}T00:00:00+05:30`
      : new Date(form.start).toISOString(),
    ends_at: form.all_day
      ? `${addDays(form.end, 1)}T00:00:00+05:30`
      : new Date(form.end).toISOString(),
    all_day: form.all_day,
    location: form.location.trim() || null,
    audience_type: form.audience.audience_type,
    audience_ref:
      form.audience.audience_type === 'whole_school' ? null : form.audience.audience_ref,
    status: form.status,
  };
}

function whenLabel(e: CalendarEvent): string {
  if (e.all_day) {
    const start = kolkataDateOf(e.starts_at);
    const endInclusive = addDays(kolkataDateOf(e.ends_at), -1);
    return endInclusive > start
      ? `${fmtDateKolkata(e.starts_at)} – ${fmtDateKolkata(`${endInclusive}T00:00:00+05:30`)} · all day`
      : `${fmtDateKolkata(e.starts_at)} · all day`;
  }
  return `${fmtDateTimeKolkata(e.starts_at)} – ${fmtDateTimeKolkata(e.ends_at)}`;
}

export function CalendarPage() {
  const { user, canWrite } = useAuth();
  const isAccounts = user?.active_role === 'accounts';
  const [from, setFrom] = useState(todayKolkata());
  const [to, setTo] = useState(addDays(todayKolkata(), 30));
  const [form, setForm] = useState<EventForm>(emptyForm);
  const [editing, setEditing] = useState<CalendarEvent | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<unknown>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<CalendarEvent | null>(null);

  const rangeValid = Boolean(from && to && to >= from);
  const list = useAsync(
    () => {
      if (!rangeValid) return Promise.resolve([] as CalendarEvent[]);
      const fromIso = `${from}T00:00:00+05:30`;
      const toIso = `${addDays(to, 1)}T00:00:00+05:30`;
      return (isAccounts
        ? m3Api.calendarEvents(fromIso, toIso)
        : m3Api.adminCalendarEvents(fromIso, toIso)
      ).then((r) => r.events);
    },
    [isAccounts, from, to, rangeValid],
  );

  const resetForm = () => {
    setForm(emptyForm());
    setEditing(null);
    setFormError(null);
  };

  const validate = (): string | null => {
    if (!form.title.trim()) return 'A title is required.';
    const aud = audienceError(form.audience);
    if (aud) return aud;
    if (!form.start || !form.end) return 'Start and end are required.';
    if (form.all_day && form.end < form.start) return 'End date must not be before the start date.';
    if (!form.all_day && new Date(form.end) <= new Date(form.start)) {
      return 'End time must be after the start time.';
    }
    return null;
  };

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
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
        await m3Api.updateCalendarEvent(editing.id, payload);
        setSuccess(`Event “${payload.title}” updated.`);
      } else {
        await m3Api.createCalendarEvent(payload);
        setSuccess(
          payload.status === 'published'
            ? `Event “${payload.title}” created and published.`
            : `Draft event “${payload.title}” created.`,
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

  const publishDraft = async (event: CalendarEvent) => {
    setBusy(true);
    setFormError(null);
    setSuccess(null);
    try {
      await m3Api.updateCalendarEvent(event.id, { status: 'published' });
      setSuccess(`Event “${event.title}” published.`);
      list.reload();
    } catch (err) {
      setFormError(err);
    } finally {
      setBusy(false);
    }
  };

  const runDelete = async () => {
    if (!confirmDelete) return;
    setBusy(true);
    setFormError(null);
    setSuccess(null);
    try {
      await m3Api.deleteCalendarEvent(confirmDelete.id);
      setSuccess(`Event “${confirmDelete.title}” deleted.`);
      if (editing?.id === confirmDelete.id) resetForm();
      setConfirmDelete(null);
      list.reload();
    } catch (err) {
      setFormError(err);
      setConfirmDelete(null);
    } finally {
      setBusy(false);
    }
  };

  const events = list.data ?? [];

  return (
    <div>
      <PageHeader
        title="Calendar"
        subtitle={
          isAccounts
            ? 'Published events visible to the Accounts role (whole-school and staff events).'
            : 'School events including drafts. Publishing an event notifies its audience in the app (push/SMS are not enabled).'
        }
        actions={
          <div className="flex items-end gap-2">
            <Field label="From">
              <Input type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
            </Field>
            <Field label="To">
              <Input type="date" value={to} onChange={(e) => setTo(e.target.value)} />
            </Field>
            <Button
              variant="secondary"
              onClick={() => {
                setFrom(todayKolkata());
                setTo(addDays(todayKolkata(), 30));
              }}
            >
              Next 30 days
            </Button>
          </div>
        }
      />
      {!canWrite && user ? <ReadOnlyNote role={roleLabel(user.active_role)} /> : null}
      {success ? <SuccessBanner message={success} /> : null}
      {formError && !canWrite ? (
        <div className="mb-4">
          <ErrorBanner error={formError} />
        </div>
      ) : null}
      {!rangeValid ? (
        <div className="mb-4">
          <ErrorBanner error={new Error('The “To” date must be on or after the “From” date.')} />
        </div>
      ) : null}

      <div className={canWrite ? 'grid grid-cols-1 gap-4 lg:grid-cols-3' : ''}>
        <div className={canWrite ? 'lg:col-span-2' : ''}>
          <Card title={`Events — ${from} to ${to}`}>
            {list.loading ? <Loading label="Loading events…" /> : null}
            {list.error ? <ErrorBanner error={list.error} onRetry={list.reload} /> : null}
            {rangeValid && list.data && events.length === 0 ? (
              <EmptyState message="No events overlap this date range." />
            ) : null}
            {events.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th scope="col">Event</th>
                      <th scope="col">When</th>
                      <th scope="col">Audience</th>
                      <th scope="col">Location</th>
                      <th scope="col">Status</th>
                      <th scope="col">
                        <span className="sr-only">Actions</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {events.map((e) => (
                      <tr key={e.id}>
                        <td>
                          <button
                            className="text-left font-medium text-ink hover:text-accentText"
                            onClick={() => setExpanded(expanded === e.id ? null : e.id)}
                            aria-expanded={expanded === e.id}
                          >
                            {e.title}
                          </button>
                          <p className="text-xs text-secondary">
                            {e.category}
                            {e.author ? ` · by ${e.author}` : ''}
                          </p>
                          {expanded === e.id && e.description ? (
                            <p className="mt-2 max-w-xl whitespace-pre-wrap text-sm text-ink">
                              {e.description}
                            </p>
                          ) : null}
                        </td>
                        <td className="whitespace-nowrap text-secondary">{whenLabel(e)}</td>
                        <td>{e.audience_label ?? e.audience_type.replace(/_/g, ' ')}</td>
                        <td className="text-secondary">{e.location ?? '—'}</td>
                        <td>
                          <StatusPill status={e.status} />
                        </td>
                        <td>
                          <div className="flex flex-wrap justify-end gap-1">
                            {e.status === 'draft' ? (
                              <Button
                                variant="ghost"
                                disabled={!canWrite || busy}
                                title={
                                  canWrite ? undefined : 'Only a School Admin can publish events'
                                }
                                onClick={() => void publishDraft(e)}
                              >
                                Publish
                              </Button>
                            ) : null}
                            <Button
                              variant="ghost"
                              disabled={!canWrite || busy}
                              title={canWrite ? undefined : 'Only a School Admin can edit events'}
                              onClick={() => {
                                setEditing(e);
                                setForm(formFromEvent(e));
                                setFormError(null);
                                setSuccess(null);
                              }}
                            >
                              Edit
                            </Button>
                            <Button
                              variant="ghost"
                              disabled={!canWrite || busy}
                              title={canWrite ? undefined : 'Only a School Admin can delete events'}
                              onClick={() => setConfirmDelete(e)}
                            >
                              Delete
                            </Button>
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
          <Card title={editing ? 'Edit event' : 'New event'}>
            <form onSubmit={onSubmit} className="space-y-3">
              <Field label="Title *">
                <Input
                  value={form.title}
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                  required
                  placeholder="e.g. Annual sports day"
                />
              </Field>
              <Field label="Description">
                <Textarea
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  rows={3}
                  className="font-sans"
                  placeholder="Details shown in the app…"
                />
              </Field>
              <Field label="Category">
                <Input
                  value={form.category}
                  onChange={(e) => setForm({ ...form, category: e.target.value })}
                  list="event-categories"
                  placeholder="general"
                />
                <datalist id="event-categories">
                  <option value="general" />
                  <option value="exam" />
                  <option value="academic" />
                  <option value="event" />
                  <option value="holiday" />
                </datalist>
              </Field>
              <Checkbox
                label="All-day event"
                checked={form.all_day}
                onChange={(v) =>
                  setForm({
                    ...form,
                    all_day: v,
                    start: v ? form.start.slice(0, 10) : `${form.start.slice(0, 10)}T09:00`,
                    end: v ? form.end.slice(0, 10) : `${form.end.slice(0, 10)}T10:00`,
                  })
                }
              />
              <div className="grid grid-cols-1 gap-3 min-[480px]:grid-cols-2">
                <Field label={form.all_day ? 'Start date *' : 'Starts *'}>
                  <Input
                    type={form.all_day ? 'date' : 'datetime-local'}
                    value={form.start}
                    onChange={(e) => setForm({ ...form, start: e.target.value })}
                    required
                  />
                </Field>
                <Field label={form.all_day ? 'End date *' : 'Ends *'}>
                  <Input
                    type={form.all_day ? 'date' : 'datetime-local'}
                    value={form.end}
                    onChange={(e) => setForm({ ...form, end: e.target.value })}
                    required
                  />
                </Field>
              </div>
              <Field label="Location">
                <Input
                  value={form.location}
                  onChange={(e) => setForm({ ...form, location: e.target.value })}
                  placeholder="e.g. Main ground"
                />
              </Field>
              <AudiencePicker
                value={form.audience}
                onChange={(audience) => setForm({ ...form, audience })}
              />
              <Field label="Status">
                <Select
                  value={form.status}
                  onChange={(e) =>
                    setForm({ ...form, status: e.target.value as 'draft' | 'published' })
                  }
                >
                  <option value="published">Published</option>
                  <option value="draft">Draft (admin/principal only)</option>
                </Select>
              </Field>
              {formError ? <ErrorBanner error={formError} /> : null}
              <Button type="submit" disabled={busy} className="w-full">
                {busy ? 'Saving…' : editing ? 'Save changes' : 'Create event'}
              </Button>
              {editing ? (
                <Button type="button" variant="ghost" className="w-full" onClick={resetForm}>
                  Cancel editing
                </Button>
              ) : null}
            </form>
          </Card>
        ) : null}
      </div>

      {confirmDelete ? (
        <ConfirmDialog
          title={`Delete “${confirmDelete.title}”?`}
          message="This event will be permanently deleted for everyone. This cannot be undone."
          confirmLabel="Delete event"
          busy={busy}
          onCancel={() => setConfirmDelete(null)}
          onConfirm={() => void runDelete()}
        />
      ) : null}
    </div>
  );
}

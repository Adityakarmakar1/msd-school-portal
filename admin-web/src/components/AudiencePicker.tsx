import { api } from '../lib/api';
import { roleLabel } from '../lib/auth';
import { useAsync } from '../lib/hooks';
import type { AudienceType, Grade, Section } from '../lib/types';
import { ErrorBanner, Field, Select } from './ui';

export interface AudienceValue {
  audience_type: AudienceType;
  audience_ref: string | null;
}

export const AUDIENCE_ROLES = [
  'student',
  'guardian',
  'teacher',
  'school_admin',
  'principal',
  'accounts',
  'staff',
] as const;

const TYPE_LABELS: Record<AudienceType, string> = {
  whole_school: 'Whole school',
  grade: 'One grade',
  section: 'One section',
  role: 'One role',
};

/**
 * Audience picker shared by Notices and Calendar. Grade/section options come
 * from the existing academic-setup APIs (/admin/grades, /admin/sections);
 * role options are the contract's fixed list (`staff` = all staff roles).
 */
export function AudiencePicker({
  value,
  onChange,
  disabled,
}: {
  value: AudienceValue;
  onChange: (v: AudienceValue) => void;
  disabled?: boolean;
}) {
  const needsSetup = value.audience_type === 'grade' || value.audience_type === 'section';
  const grades = useAsync(
    () =>
      needsSetup
        ? api.get<{ items: Grade[] }>('/admin/grades')
        : Promise.resolve({ items: [] as Grade[] }),
    [needsSetup],
  );
  const sections = useAsync(
    () =>
      value.audience_type === 'section'
        ? api.get<{ items: Section[] }>('/admin/sections')
        : Promise.resolve({ items: [] as Section[] }),
    [value.audience_type],
  );

  const gradeName = (id: string) => grades.data?.items.find((g) => g.id === id)?.name ?? '—';
  const sortedGrades = [...(grades.data?.items ?? [])].sort(
    (a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0),
  );
  const sortedSections = [...(sections.data?.items ?? [])].sort((a, b) =>
    `${gradeName(a.grade_id)}-${a.name}`.localeCompare(`${gradeName(b.grade_id)}-${b.name}`),
  );

  return (
    <div className="space-y-3">
      <Field label="Audience *">
        <Select
          value={value.audience_type}
          disabled={disabled}
          onChange={(e) =>
            onChange({ audience_type: e.target.value as AudienceType, audience_ref: null })
          }
        >
          {(Object.keys(TYPE_LABELS) as AudienceType[]).map((t) => (
            <option key={t} value={t}>
              {TYPE_LABELS[t]}
            </option>
          ))}
        </Select>
      </Field>

      {value.audience_type === 'grade' ? (
        <Field label="Grade *">
          <Select
            value={value.audience_ref ?? ''}
            disabled={disabled || grades.loading}
            required
            onChange={(e) => onChange({ ...value, audience_ref: e.target.value || null })}
          >
            <option value="">{grades.loading ? 'Loading grades…' : '— Select grade —'}</option>
            {sortedGrades.map((g) => (
              <option key={g.id} value={g.id}>
                Grade {g.name}
              </option>
            ))}
          </Select>
        </Field>
      ) : null}

      {value.audience_type === 'section' ? (
        <Field label="Section *">
          <Select
            value={value.audience_ref ?? ''}
            disabled={disabled || sections.loading || grades.loading}
            required
            onChange={(e) => onChange({ ...value, audience_ref: e.target.value || null })}
          >
            <option value="">
              {sections.loading ? 'Loading sections…' : '— Select section —'}
            </option>
            {sortedSections.map((s) => (
              <option key={s.id} value={s.id}>
                {gradeName(s.grade_id)}-{s.name}
              </option>
            ))}
          </Select>
        </Field>
      ) : null}

      {value.audience_type === 'role' ? (
        <Field label="Role *" hint="Staff = teachers, school admin, principal and accounts.">
          <Select
            value={value.audience_ref ?? ''}
            disabled={disabled}
            required
            onChange={(e) => onChange({ ...value, audience_ref: e.target.value || null })}
          >
            <option value="">— Select role —</option>
            {AUDIENCE_ROLES.map((r) => (
              <option key={r} value={r}>
                {r === 'staff' ? 'All staff' : roleLabel(r)}
              </option>
            ))}
          </Select>
        </Field>
      ) : null}

      {grades.error ? <ErrorBanner error={grades.error} onRetry={grades.reload} /> : null}
      {sections.error ? <ErrorBanner error={sections.error} onRetry={sections.reload} /> : null}
    </div>
  );
}

/** Client-side mirror of the contract rule; the server still validates. */
export function audienceError(v: AudienceValue): string | null {
  if (v.audience_type !== 'whole_school' && !v.audience_ref) {
    return `Select a ${v.audience_type} for this audience.`;
  }
  return null;
}

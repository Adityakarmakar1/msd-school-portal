import { api } from './api';
import { useAsync } from './hooks';
import type { Grade, Section, Subject, Term } from './types';

export interface AcademicsLookups {
  sections: Section[];
  grades: Grade[];
  subjects: Subject[];
  terms: Term[];
  sectionLabel: (s: Section) => string;
  sectionLabelById: (id: string | null) => string;
}

/** Sections/grades/subjects/terms for filter + form selects (M2 admin API). */
export function useAcademicsLookups() {
  const state = useAsync<AcademicsLookups>(async () => {
    const [sections, grades, subjects, terms] = await Promise.all([
      api.get<{ items: Section[] }>('/admin/sections'),
      api.get<{ items: Grade[] }>('/admin/grades'),
      api.get<{ items: Subject[] }>('/admin/subjects'),
      api.get<{ items: Term[] }>('/admin/terms'),
    ]);
    const gradeName = (gradeId: string) =>
      (grades.items ?? []).find((g) => g.id === gradeId)?.name ?? '';
    const sectionLabel = (s: Section) => {
      const g = gradeName(s.grade_id);
      return g ? `${g}-${s.name}` : s.name;
    };
    return {
      sections: sections.items ?? [],
      grades: grades.items ?? [],
      subjects: subjects.items ?? [],
      terms: terms.items ?? [],
      sectionLabel,
      sectionLabelById: (id) => {
        const s = (sections.items ?? []).find((x) => x.id === id);
        return s ? sectionLabel(s) : '—';
      },
    };
  }, []);
  return state;
}

export function classLabel(grade: string | null, section: string | null): string {
  return [grade, section].filter(Boolean).join('-') || '—';
}

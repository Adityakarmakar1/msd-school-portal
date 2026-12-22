import { useMemo, useRef, useState } from 'react';
import {
  ApiError,
  api,
  fmtDateKolkata,
  fmtDateTimeKolkata,
  fmtINR,
  m5Api,
  paiseToRupeeInput,
  parseRupeesToPaise,
  todayKolkata,
} from '../lib/api';
import { useAuth } from '../lib/auth';
import { useAsync } from '../lib/hooks';
import type {
  FeeConcession,
  FeeHead,
  FeeInvoice,
  FeePayment,
  FeeStructure,
  Grade,
  Receipt,
  Section,
  Student,
  Term,
} from '../lib/types';
import {
  Button,
  Card,
  Checkbox,
  ConfirmDialog,
  EmptyState,
  ErrorBanner,
  Field,
  handleTabListKeyDown,
  Input,
  Loading,
  LogoTile,
  Modal,
  PageHeader,
  Select,
  StatusPill,
  SuccessBanner,
  Textarea,
} from '../components/ui';

/* M5 fees & accounts console (docs/M5_API_CONTRACT.md).
 * school_admin + accounts: full finance read/write. Principal: read-only
 * (write controls hidden; the API also returns 403). Teacher/student/
 * guardian never reach this page (nav hidden + console role gate).
 * All amounts are integer paise from the API; ₹ shown via fmtINR.
 * Online payment is a disabled, labelled adapter — no checkout exists. */

const BTN = 'min-h-[48px] px-4';
const INP = 'min-h-[48px]';

type Tab = 'overview' | 'invoices' | 'payments' | 'structures' | 'ledger';

interface InvoiceFilters {
  status: string; // '' | invoice status | 'open' (unpaid + partially paid)
  overdueOnly: boolean;
  gradeId: string;
  sectionId: string;
  termId: string;
  search: string;
}

const EMPTY_FILTERS: InvoiceFilters = {
  status: '',
  overdueOnly: false,
  gradeId: '',
  sectionId: '',
  termId: '',
  search: '',
};

interface BaseData {
  structures: FeeStructure[];
  heads: FeeHead[];
  students: Student[];
  invoices: FeeInvoice[];
  grades: { id: string; name: string }[];
  terms: { id: string; name: string }[];
  sections: { id: string; label: string; gradeName: string }[];
  /** True when grade/term/section lists were derived from finance data
   *  because the role cannot read the admin academics endpoints. */
  derivedLookups: boolean;
}

/** Grade/term/section lookups. /admin/grades|terms|sections are
 *  school_admin+principal only, so for Accounts (the finance operator)
 *  the lists are derived from fee structures + the student list, which
 *  Accounts may read. Derived grade/term lists therefore only contain
 *  grades/terms that already have a fee structure. */
async function loadBase(role: string): Promise<BaseData> {
  const [structures, heads, studentsRes, invoices] = await Promise.all([
    m5Api.structures({}),
    m5Api.feeHeads(),
    api.get<{ students: Student[] }>('/admin/students'),
    m5Api.invoices({}),
  ]);
  const students = studentsRes.students ?? [];

  const derivedGrades = new Map<string, string>();
  const derivedTerms = new Map<string, string>();
  for (const s of structures) {
    if (s.grade) derivedGrades.set(s.grade_id, s.grade);
    if (s.term) derivedTerms.set(s.term_id, s.term);
  }
  const derivedSections = new Map<string, { id: string; label: string; gradeName: string }>();
  for (const st of students) {
    if (st.section_id && st.section) {
      derivedSections.set(st.section_id, {
        id: st.section_id,
        label: st.grade ? `${st.grade}-${st.section}` : st.section,
        gradeName: st.grade ?? '',
      });
    }
  }
  const byName = (a: { name: string }, b: { name: string }) => a.name.localeCompare(b.name);
  const derived: Pick<BaseData, 'grades' | 'terms' | 'sections' | 'derivedLookups'> = {
    grades: [...derivedGrades].map(([id, name]) => ({ id, name })).sort(byName),
    terms: [...derivedTerms].map(([id, name]) => ({ id, name })).sort(byName),
    sections: [...derivedSections.values()].sort((a, b) => a.label.localeCompare(b.label)),
    derivedLookups: true,
  };

  if (role === 'accounts') {
    return { structures, heads, students, invoices, ...derived };
  }
  try {
    const [grades, terms, sections] = await Promise.all([
      api.get<{ items: Grade[] }>('/admin/grades'),
      api.get<{ items: Term[] }>('/admin/terms'),
      api.get<{ items: Section[] }>('/admin/sections'),
    ]);
    const gradeName = (id: string) => (grades.items ?? []).find((g) => g.id === id)?.name ?? '';
    return {
      structures,
      heads,
      students,
      invoices,
      grades: (grades.items ?? []).map((g) => ({ id: g.id, name: g.name })).sort(byName),
      terms: (terms.items ?? []).map((t) => ({ id: t.id, name: t.name })).sort(byName),
      sections: (sections.items ?? [])
        .map((s) => ({
          id: s.id,
          label: gradeName(s.grade_id) ? `${gradeName(s.grade_id)}-${s.name}` : s.name,
          gradeName: gradeName(s.grade_id),
        }))
        .sort((a, b) => a.label.localeCompare(b.label)),
      derivedLookups: false,
    };
  } catch {
    return { structures, heads, students, invoices, ...derived };
  }
}

function modeLabel(mode: string): string {
  switch (mode) {
    case 'cash':
      return 'Cash';
    case 'cheque':
      return 'Cheque';
    case 'upi_office':
      return 'UPI (at office)';
    case 'bank_transfer':
      return 'Bank transfer';
    case 'online':
      return 'Online';
    default:
      return mode.replace(/_/g, ' ');
  }
}

function classOf(inv: FeeInvoice): string {
  return [inv.grade, inv.section].filter(Boolean).join('-') || '—';
}

export function FeesPage() {
  const { user, canWriteFinance } = useAuth();
  const role = user?.active_role ?? '';
  const [tab, setTab] = useState<Tab>('overview');
  const [filters, setFilters] = useState<InvoiceFilters>(EMPTY_FILTERS);
  const [paymentsTodayOnly, setPaymentsTodayOnly] = useState(false);
  const [selectedInvoiceId, setSelectedInvoiceId] = useState<string | null>(null);
  const [ledgerStudentId, setLedgerStudentId] = useState('');
  const [receiptId, setReceiptId] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  const bump = () => setTick((t) => t + 1);

  const base = useAsync(() => loadBase(role), [role, tick]);
  const summary = useAsync(() => m5Api.summary(), [tick]);
  const online = useAsync(() => m5Api.onlinePaymentStatus(), [tick]);

  if (role !== 'school_admin' && role !== 'principal' && role !== 'accounts') {
    return (
      <div>
        <PageHeader title="Fees" />
        <Card>
          <EmptyState message="Fee records are not available for your role. Accounts, School Admin and Principal use this console; teachers have no fee access, and students/guardians use the mobile app." />
        </Card>
      </div>
    );
  }

  const goInvoices = (patch: Partial<InvoiceFilters>) => {
    setFilters({ ...EMPTY_FILTERS, ...patch });
    setSelectedInvoiceId(null);
    setTab('invoices');
  };
  const openInvoice = (id: string) => setSelectedInvoiceId(id);
  const openLedger = (studentId: string) => {
    setLedgerStudentId(studentId);
    setSelectedInvoiceId(null);
    setTab('ledger');
  };

  const tabs: { key: Tab; label: string }[] = [
    { key: 'overview', label: 'Overview' },
    { key: 'invoices', label: 'Invoices' },
    { key: 'payments', label: 'Payments' },
    { key: 'structures', label: 'Fee Structures' },
    { key: 'ledger', label: 'Student Ledger' },
  ];

  return (
    <div>
      <PageHeader
        title="Fees & Accounts"
        subtitle="Fee structures, invoices, office payments and receipts (synthetic demo data). Amounts in ₹; the API stores integer paise."
      />
      {role === 'principal' ? (
        <p className="mb-4 rounded-md border border-gold/40 bg-accentSurface px-4 py-2.5 text-sm text-accentText">
          You are signed in as <strong>Principal</strong> — finance is read-only for this role.
          Recording payments, concessions, waivers and structure changes are done by Accounts or
          School Admin (the API returns 403 for Principal writes).
        </p>
      ) : null}
      {notice ? <SuccessBanner message={notice} /> : null}

      {selectedInvoiceId ? (
        <InvoiceDetail
          invoiceId={selectedInvoiceId}
          canWrite={canWriteFinance}
          base={base.data}
          onBack={() => setSelectedInvoiceId(null)}
          onChanged={(msg) => {
            setNotice(msg);
            bump();
          }}
          onReceipt={setReceiptId}
          onLedger={openLedger}
        />
      ) : (
        <>
          <div
            className="mb-4 flex flex-wrap gap-2"
            role="tablist"
            aria-label="Fees sections"
            onKeyDown={handleTabListKeyDown}
          >
            {tabs.map((t) => (
              <button
                key={t.key}
                role="tab"
                aria-selected={tab === t.key}
                tabIndex={tab === t.key ? 0 : -1}
                onClick={() => setTab(t.key)}
                className={`min-h-[48px] rounded-md px-4 text-sm transition ${
                  tab === t.key
                    ? 'bg-gradient-to-r from-goldLight to-gold font-semibold text-onPrimary'
                    : 'border border-outline bg-white text-ink hover:bg-accentSurface/60'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {base.loading && !base.data ? <Loading label="Loading fees…" /> : null}
          {base.error ? <ErrorBanner error={base.error} onRetry={base.reload} /> : null}

          {tab === 'overview' ? (
            <OverviewTab
              summary={summary}
              online={online}
              invoices={base.data?.invoices ?? []}
              onInvoices={goInvoices}
              onPaymentsToday={() => {
                setPaymentsTodayOnly(true);
                setTab('payments');
              }}
              onInvoice={openInvoice}
              onLedger={openLedger}
            />
          ) : null}
          {tab === 'invoices' && base.data ? (
            <InvoicesTab
              base={base.data}
              canWrite={canWriteFinance}
              filters={filters}
              setFilters={setFilters}
              tick={tick}
              onInvoice={openInvoice}
              onLedger={openLedger}
              onChanged={(msg) => {
                setNotice(msg);
                bump();
              }}
            />
          ) : null}
          {tab === 'payments' && base.data ? (
            <PaymentsTab
              base={base.data}
              canWrite={canWriteFinance}
              todayOnly={paymentsTodayOnly}
              setTodayOnly={setPaymentsTodayOnly}
              tick={tick}
              onReceipt={setReceiptId}
              onInvoice={openInvoice}
              onLedger={openLedger}
              onChanged={(msg) => {
                setNotice(msg);
                bump();
              }}
            />
          ) : null}
          {tab === 'structures' && base.data ? (
            <StructuresTab
              base={base.data}
              canWrite={canWriteFinance}
              onChanged={(msg) => {
                setNotice(msg);
                bump();
              }}
            />
          ) : null}
          {tab === 'ledger' && base.data ? (
            <LedgerTab
              base={base.data}
              canWrite={canWriteFinance}
              studentId={ledgerStudentId}
              setStudentId={setLedgerStudentId}
              tick={tick}
              onInvoice={openInvoice}
              onReceipt={setReceiptId}
              onChanged={(msg) => {
                setNotice(msg);
                bump();
              }}
            />
          ) : null}
        </>
      )}

      {receiptId ? (
        <ReceiptModal receiptId={receiptId} onClose={() => setReceiptId(null)} />
      ) : null}
    </div>
  );
}

/* ---------- Overview: collections summary + disabled online panel ---------- */

function OverviewTab({
  summary,
  online,
  invoices,
  onInvoices,
  onPaymentsToday,
  onInvoice,
  onLedger,
}: {
  summary: ReturnType<typeof useAsync<Awaited<ReturnType<typeof m5Api.summary>>>>;
  online: ReturnType<typeof useAsync<Awaited<ReturnType<typeof m5Api.onlinePaymentStatus>>>>;
  invoices: FeeInvoice[];
  onInvoices: (patch: Partial<InvoiceFilters>) => void;
  onPaymentsToday: () => void;
  onInvoice: (id: string) => void;
  onLedger: (studentId: string) => void;
}) {
  const s = summary.data;
  const overdue = invoices.filter((i) => i.is_overdue);
  const overdueAmount = overdue.reduce((sum, i) => sum + i.balance_paise, 0);
  const byStatus = s?.invoices_by_status ?? {};

  const cards: { label: string; value: string; hint: string; onClick: () => void }[] = s
    ? [
        {
          label: 'Collections today',
          value: fmtINR(s.collections_today_paise),
          hint: `${s.collections_today_count} payment(s) recorded for today — view payments`,
          onClick: onPaymentsToday,
        },
        {
          label: 'Outstanding',
          value: fmtINR(s.outstanding_total_paise),
          hint: `${s.open_invoices} open invoice(s) — view open invoices`,
          onClick: () => onInvoices({ status: 'open' }),
        },
        {
          label: 'Overdue',
          value: `${s.overdue_count} invoice(s)`,
          hint: `${fmtINR(overdueAmount)} overdue — view overdue invoices`,
          onClick: () => onInvoices({ overdueOnly: true }),
        },
        {
          label: 'Paid',
          value: `${byStatus.paid ?? 0} invoice(s)`,
          hint: 'Fully paid — view paid invoices',
          onClick: () => onInvoices({ status: 'paid' }),
        },
        {
          label: 'Partially paid',
          value: `${byStatus.partially_paid ?? 0} invoice(s)`,
          hint: 'Part payment received, balance remains — view',
          onClick: () => onInvoices({ status: 'partially_paid' }),
        },
        {
          label: 'Unpaid',
          value: `${byStatus.unpaid ?? 0} invoice(s)`,
          hint: 'No payment yet — view unpaid invoices',
          onClick: () => onInvoices({ status: 'unpaid' }),
        },
      ]
    : [];

  return (
    <div className="space-y-4">
      {summary.loading && !s ? <Loading label="Loading collections summary…" /> : null}
      {summary.error ? <ErrorBanner error={summary.error} onRetry={summary.reload} /> : null}
      {s ? (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
          {cards.map((c) => (
            <button
              key={c.label}
              onClick={c.onClick}
              className="min-h-[48px] rounded-lg border border-outline bg-white p-4 text-left shadow-sm transition hover:border-gold/60 hover:bg-accentSurface/40"
              aria-label={`${c.label}: ${c.value}. ${c.hint}`}
            >
              <p className="text-xs font-semibold uppercase tracking-wide text-secondary">
                {c.label}
              </p>
              <p className="mt-1 text-2xl font-semibold text-navy">{c.value}</p>
              <p className="mt-1 text-xs text-secondary">{c.hint}</p>
            </button>
          ))}
        </div>
      ) : null}

      <Card title="Online payment">
        {online.loading && !online.data ? (
          <Loading label="Checking online payment status…" />
        ) : online.error ? (
          <ErrorBanner error={online.error} onRetry={online.reload} />
        ) : online.data ? (
          <div className="flex flex-wrap items-center gap-3">
            <StatusPill status={online.data.enabled ? 'active' : 'disabled'} />
            <p className="text-sm text-ink">
              <strong>{online.data.label}</strong>
              {online.data.message ? (
                <span className="block text-secondary">{online.data.message}</span>
              ) : null}
            </p>
            <Button variant="secondary" className={`${BTN} ml-auto`} disabled aria-disabled="true">
              Pay online (not enabled)
            </Button>
          </div>
        ) : null}
        <p className="mt-2 text-xs text-secondary">
          No payment gateway, checkout or provider keys exist in this build. Fees are paid at the
          school office (cash / cheque / UPI at office / bank transfer) and recorded here by
          Accounts or School Admin, which issues a receipt.
        </p>
      </Card>

      <Card title="Overdue invoices">
        {overdue.length === 0 ? (
          <EmptyState message="No overdue invoices." />
        ) : (
          <div className="overflow-x-auto">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Invoice</th>
                  <th scope="col">Student</th>
                  <th scope="col">Class</th>
                  <th scope="col">Due date</th>
                  <th scope="col">Balance</th>
                  <th scope="col">Status</th>
                </tr>
              </thead>
              <tbody>
                {overdue.slice(0, 10).map((inv) => (
                  <tr key={inv.id}>
                    <td>
                      <button
                        className="min-h-[48px] font-medium text-accentText hover:underline"
                        onClick={() => onInvoice(inv.id)}
                      >
                        {inv.invoice_number}
                      </button>
                    </td>
                    <td>
                      <button
                        className="min-h-[48px] text-left hover:underline"
                        onClick={() => onLedger(inv.student_id)}
                      >
                        {inv.display_name}
                        <span className="block text-xs text-secondary">{inv.admission_no}</span>
                      </button>
                    </td>
                    <td>{classOf(inv)}</td>
                    <td>{fmtDateKolkata(inv.due_date)}</td>
                    <td className="font-medium">{fmtINR(inv.balance_paise)}</td>
                    <td>
                      <StatusPill status={inv.status} />{' '}
                      <StatusPill status="overdue" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {overdue.length > 10 ? (
              <button
                className="mt-2 min-h-[48px] text-sm font-medium text-accentText hover:underline"
                onClick={() => onInvoices({ overdueOnly: true })}
              >
                View all {overdue.length} overdue invoices →
              </button>
            ) : null}
          </div>
        )}
      </Card>
    </div>
  );
}

/* ---------- Invoices: filters, generate, list ---------- */

function InvoicesTab({
  base,
  canWrite,
  filters,
  setFilters,
  tick,
  onInvoice,
  onLedger,
  onChanged,
}: {
  base: BaseData;
  canWrite: boolean;
  filters: InvoiceFilters;
  setFilters: (f: InvoiceFilters) => void;
  tick: number;
  onInvoice: (id: string) => void;
  onLedger: (studentId: string) => void;
  onChanged: (msg: string) => void;
}) {
  const serverStatus =
    filters.status && filters.status !== 'open' ? filters.status : undefined;
  const list = useAsync(
    () =>
      m5Api.invoices({
        status: serverStatus,
        grade_id: filters.gradeId || undefined,
        section_id: filters.sectionId || undefined,
        term_id: filters.termId || undefined,
      }),
    [serverStatus, filters.gradeId, filters.sectionId, filters.termId, tick],
  );

  const rows = useMemo(() => {
    let out = list.data ?? [];
    if (filters.status === 'open') {
      out = out.filter((i) => i.status === 'unpaid' || i.status === 'partially_paid');
    }
    if (filters.overdueOnly) out = out.filter((i) => i.is_overdue);
    const q = filters.search.trim().toLowerCase();
    if (q) {
      out = out.filter(
        (i) =>
          i.display_name.toLowerCase().includes(q) ||
          i.admission_no.toLowerCase().includes(q) ||
          i.invoice_number.toLowerCase().includes(q),
      );
    }
    return out;
  }, [list.data, filters.status, filters.overdueOnly, filters.search]);

  const set = (patch: Partial<InvoiceFilters>) => setFilters({ ...filters, ...patch });

  return (
    <div className="space-y-4">
      {canWrite ? <GenerateInvoices base={base} onChanged={onChanged} /> : null}

      <Card title="Invoices">
        <div className="mb-3 flex flex-wrap items-end gap-3">
          <Field label="Search student / invoice">
            <Input
              className={INP}
              value={filters.search}
              onChange={(e) => set({ search: e.target.value })}
              placeholder="Name, admission no. or INV-…"
              aria-label="Search invoices by student name, admission number or invoice number"
            />
          </Field>
          <Field label="Grade">
            <Select
              className={INP}
              value={filters.gradeId}
              onChange={(e) => set({ gradeId: e.target.value })}
              aria-label="Filter by grade"
            >
              <option value="">All grades</option>
              {base.grades.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Section">
            <Select
              className={INP}
              value={filters.sectionId}
              onChange={(e) => set({ sectionId: e.target.value })}
              aria-label="Filter by section"
            >
              <option value="">All sections</option>
              {base.sections.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.label}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Term">
            <Select
              className={INP}
              value={filters.termId}
              onChange={(e) => set({ termId: e.target.value })}
              aria-label="Filter by term"
            >
              <option value="">All terms</option>
              {base.terms.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Status">
            <Select
              className={INP}
              value={filters.status}
              onChange={(e) => set({ status: e.target.value })}
              aria-label="Filter by status"
            >
              <option value="">All statuses</option>
              <option value="open">Open (unpaid + partially paid)</option>
              <option value="unpaid">Unpaid</option>
              <option value="partially_paid">Partially paid</option>
              <option value="paid">Paid</option>
              <option value="waived">Waived</option>
              <option value="cancelled">Cancelled</option>
            </Select>
          </Field>
          <div className="pb-1">
            <Checkbox
              label="Overdue only"
              checked={filters.overdueOnly}
              onChange={(v) => set({ overdueOnly: v })}
            />
          </div>
          <Button variant="ghost" className={BTN} onClick={() => setFilters(EMPTY_FILTERS)}>
            Clear filters
          </Button>
        </div>

        {list.loading && !list.data ? <Loading label="Loading invoices…" /> : null}
        {list.error ? <ErrorBanner error={list.error} onRetry={list.reload} /> : null}
        {list.data && rows.length === 0 ? (
          <EmptyState message="No invoices match these filters." />
        ) : null}
        {rows.length > 0 ? (
          <>
            <p className="mb-2 text-xs text-secondary">
              {rows.length} invoice(s) · outstanding on this list{' '}
              {fmtINR(rows.reduce((sum, i) => sum + i.balance_paise, 0))}
            </p>
            <div className="overflow-x-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Invoice</th>
                    <th scope="col">Student</th>
                    <th scope="col">Class</th>
                    <th scope="col">Term</th>
                    <th scope="col">Due date</th>
                    <th scope="col">Total</th>
                    <th scope="col">Paid</th>
                    <th scope="col">Balance</th>
                    <th scope="col">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((inv) => (
                    <tr key={inv.id}>
                      <td>
                        <button
                          className="min-h-[48px] font-medium text-accentText hover:underline"
                          onClick={() => onInvoice(inv.id)}
                        >
                          {inv.invoice_number}
                        </button>
                        {inv.is_demo ? (
                          <span className="ml-1 rounded-full border border-gold/50 bg-accentSurface px-1.5 py-px text-[10px] font-semibold text-accentText">
                            DEMO
                          </span>
                        ) : null}
                      </td>
                      <td>
                        <button
                          className="min-h-[48px] text-left hover:underline"
                          onClick={() => onLedger(inv.student_id)}
                        >
                          {inv.display_name}
                          <span className="block text-xs text-secondary">
                            {inv.admission_no}
                          </span>
                        </button>
                      </td>
                      <td>{classOf(inv)}</td>
                      <td>{inv.term ?? '—'}</td>
                      <td>{fmtDateKolkata(inv.due_date)}</td>
                      <td>{fmtINR(inv.total_paise)}</td>
                      <td>{fmtINR(inv.paid_paise)}</td>
                      <td className="font-medium">{fmtINR(inv.balance_paise)}</td>
                      <td>
                        <StatusPill status={inv.status} />
                        {inv.is_overdue ? (
                          <>
                            {' '}
                            <StatusPill status="overdue" />
                          </>
                        ) : null}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : null}
      </Card>
    </div>
  );
}

function GenerateInvoices({
  base,
  onChanged,
}: {
  base: BaseData;
  onChanged: (msg: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [termId, setTermId] = useState('');
  const [scope, setScope] = useState<'section' | 'grade' | 'student'>('section');
  const [sectionId, setSectionId] = useState('');
  const [gradeId, setGradeId] = useState('');
  const [studentId, setStudentId] = useState('');
  const [structureId, setStructureId] = useState('');
  const [dueDate, setDueDate] = useState('');
  const [allowAdditional, setAllowAdditional] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [result, setResult] = useState<Awaited<ReturnType<typeof m5Api.generateInvoices>> | null>(
    null,
  );

  const activeStructures = base.structures.filter(
    (s) => s.status === 'active' && (!termId || s.term_id === termId),
  );
  const scopeReady =
    termId &&
    ((scope === 'section' && sectionId) ||
      (scope === 'grade' && gradeId) ||
      (scope === 'student' && studentId));
  const studentName = (id: string) =>
    base.students.find((s) => s.id === id)?.display_name ?? id;
  const skipLabel = (reason: string) =>
    reason === 'open_invoice_exists'
      ? 'already has an open invoice for this term (anti-double-billing)'
      : reason === 'no_active_structure'
        ? 'no active fee structure for their grade + term'
        : reason === 'grade_mismatch'
          ? 'fee structure grade does not match the student'
          : reason.replace(/_/g, ' ');

  const generate = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await m5Api.generateInvoices({
        term_id: termId,
        section_id: scope === 'section' ? sectionId : undefined,
        grade_id: scope === 'grade' ? gradeId : undefined,
        student_id: scope === 'student' ? studentId : undefined,
        fee_structure_id: structureId || undefined,
        due_date: dueDate || undefined,
        allow_additional: allowAdditional,
      });
      setResult(res);
      setConfirming(false);
      onChanged(
        `Invoice generation done: ${res.created_count} created, ${res.existing_count} already existed, ${res.skipped.length} skipped.`,
      );
    } catch (err) {
      setError(err);
      setConfirming(false);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card
      title="Generate invoices"
      actions={
        <Button variant="secondary" className={BTN} onClick={() => setOpen((v) => !v)}>
          {open ? 'Hide' : 'Generate…'}
        </Button>
      }
    >
      {!open ? (
        <p className="text-sm text-secondary">
          Bill a section, a whole grade or one student from the active fee structure for a term.
          Generation is idempotent — students already billed from the same structure version are
          returned as existing, never duplicated.
        </p>
      ) : (
        <div className="space-y-3">
          <div className="flex flex-wrap items-end gap-3">
            <Field label="Term">
              <Select
                className={INP}
                value={termId}
                onChange={(e) => {
                  setTermId(e.target.value);
                  setStructureId('');
                }}
                aria-label="Term to bill"
              >
                <option value="">Select term…</option>
                {base.terms.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Bill">
              <Select
                className={INP}
                value={scope}
                onChange={(e) => setScope(e.target.value as typeof scope)}
                aria-label="Generation scope"
              >
                <option value="section">A section</option>
                <option value="grade">A whole grade</option>
                <option value="student">One student</option>
              </Select>
            </Field>
            {scope === 'section' ? (
              <Field label="Section">
                <Select
                  className={INP}
                  value={sectionId}
                  onChange={(e) => setSectionId(e.target.value)}
                  aria-label="Section to bill"
                >
                  <option value="">Select section…</option>
                  {base.sections.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.label}
                    </option>
                  ))}
                </Select>
              </Field>
            ) : null}
            {scope === 'grade' ? (
              <Field label="Grade">
                <Select
                  className={INP}
                  value={gradeId}
                  onChange={(e) => setGradeId(e.target.value)}
                  aria-label="Grade to bill"
                >
                  <option value="">Select grade…</option>
                  {base.grades.map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.name}
                    </option>
                  ))}
                </Select>
              </Field>
            ) : null}
            {scope === 'student' ? (
              <Field label="Student">
                <Select
                  className={INP}
                  value={studentId}
                  onChange={(e) => setStudentId(e.target.value)}
                  aria-label="Student to bill"
                >
                  <option value="">Select student…</option>
                  {base.students.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.display_name}
                      {s.admission_no ? ` (${s.admission_no})` : ''}
                      {s.grade || s.section
                        ? ` · ${[s.grade, s.section].filter(Boolean).join('-')}`
                        : ''}
                    </option>
                  ))}
                </Select>
              </Field>
            ) : null}
            <Field
              label="Fee structure"
              hint="Default: active structure for each student's grade + term."
            >
              <Select
                className={INP}
                value={structureId}
                onChange={(e) => setStructureId(e.target.value)}
                aria-label="Fee structure (optional)"
              >
                <option value="">Active structure (default)</option>
                {activeStructures.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.grade ?? ''} · {s.term ?? ''} · v{s.version} · {fmtINR(s.total_paise)}
                    {s.is_demo ? ' · DEMO' : ''}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Due date (optional)" hint="Default: the structure's due date.">
              <Input
                className={INP}
                type="date"
                value={dueDate}
                onChange={(e) => setDueDate(e.target.value)}
                aria-label="Due date override"
              />
            </Field>
          </div>
          <Checkbox
            label="Allow an additional invoice even if the student already has an open invoice for this term (use with care — normally skipped to prevent double-billing)"
            checked={allowAdditional}
            onChange={setAllowAdditional}
          />
          {error ? <ErrorBanner error={error} /> : null}
          <div>
            <Button className={BTN} disabled={!scopeReady || busy} onClick={() => setConfirming(true)}>
              Generate invoices
            </Button>
          </div>
          {result ? (
            <div
              className="rounded-md border border-outline bg-slate-50 px-4 py-3 text-sm"
              role="status"
            >
              <p className="font-medium text-ink">
                Created {result.created_count} · already existed {result.existing_count} ·
                skipped {result.skipped.length}
              </p>
              {result.created_count === 0 && result.existing_count > 0 ? (
                <p className="mt-1 text-secondary">
                  Nothing new was billed — re-running generation is safe and creates no duplicates.
                </p>
              ) : null}
              {result.skipped.length > 0 ? (
                <ul className="mt-1 list-inside list-disc text-secondary">
                  {result.skipped.map((sk) => (
                    <li key={sk.student_id}>
                      {studentName(sk.student_id)} — {skipLabel(sk.reason)}
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>
          ) : null}
        </div>
      )}
      {confirming ? (
        <ConfirmDialog
          title="Generate invoices?"
          message={`This bills the selected ${scope} for the chosen term from the active fee structure. Students already billed from the same structure version will not be billed twice.`}
          confirmLabel="Generate"
          busy={busy}
          onConfirm={generate}
          onCancel={() => setConfirming(false)}
        />
      ) : null}
    </Card>
  );
}

/* ---------- Payments ledger list ---------- */

function PaymentsTab({
  base,
  canWrite,
  todayOnly,
  setTodayOnly,
  tick,
  onReceipt,
  onInvoice,
  onLedger,
  onChanged,
}: {
  base: BaseData;
  canWrite: boolean;
  todayOnly: boolean;
  setTodayOnly: (v: boolean) => void;
  tick: number;
  onReceipt: (receiptId: string) => void;
  onInvoice: (id: string) => void;
  onLedger: (studentId: string) => void;
  onChanged: (msg: string) => void;
}) {
  const [status, setStatus] = useState('');
  const [mode, setMode] = useState('');
  const [search, setSearch] = useState('');
  const [reversing, setReversing] = useState<FeePayment | null>(null);

  const list = useAsync(() => m5Api.payments({ status: status || undefined }), [status, tick]);
  const studentById = useMemo(
    () => new Map(base.students.map((s) => [s.id, s])),
    [base.students],
  );
  const invoiceById = useMemo(
    () => new Map(base.invoices.map((i) => [i.id, i])),
    [base.invoices],
  );
  const today = todayKolkata();

  const rows = useMemo(() => {
    let out = list.data ?? [];
    if (todayOnly) out = out.filter((p) => p.paid_on === today && p.status === 'recorded');
    if (mode) out = out.filter((p) => p.mode === mode);
    const q = search.trim().toLowerCase();
    if (q) {
      out = out.filter((p) => {
        const st = studentById.get(p.student_id);
        return (
          (p.receipt_number ?? '').toLowerCase().includes(q) ||
          (p.reference ?? '').toLowerCase().includes(q) ||
          (st?.display_name ?? '').toLowerCase().includes(q) ||
          (st?.admission_no ?? '').toLowerCase().includes(q)
        );
      });
    }
    return [...out].sort((a, b) =>
      (b.paid_on ?? '').localeCompare(a.paid_on ?? ''),
    );
  }, [list.data, todayOnly, mode, search, studentById, today]);

  return (
    <Card title="Payments">
      <div className="mb-3 flex flex-wrap items-end gap-3">
        <Field label="Search">
          <Input
            className={INP}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Receipt no., reference, student…"
            aria-label="Search payments"
          />
        </Field>
        <Field label="Status">
          <Select
            className={INP}
            value={status}
            onChange={(e) => setStatus(e.target.value)}
            aria-label="Filter payments by status"
          >
            <option value="">All statuses</option>
            <option value="recorded">Recorded</option>
            <option value="reversed">Reversed (void)</option>
            <option value="pending">Pending</option>
            <option value="failed">Failed</option>
          </Select>
        </Field>
        <Field label="Mode">
          <Select
            className={INP}
            value={mode}
            onChange={(e) => setMode(e.target.value)}
            aria-label="Filter payments by mode"
          >
            <option value="">All modes</option>
            <option value="cash">Cash</option>
            <option value="cheque">Cheque</option>
            <option value="upi_office">UPI (at office)</option>
            <option value="bank_transfer">Bank transfer</option>
            <option value="online">Online</option>
          </Select>
        </Field>
        <div className="pb-1">
          <Checkbox
            label="Collected today only"
            checked={todayOnly}
            onChange={setTodayOnly}
          />
        </div>
      </div>
      <p className="mb-2 text-xs text-secondary">
        Reversed payments stay in the ledger as void — history is never deleted. Receipt numbers
        are never reused.
      </p>
      {list.loading && !list.data ? <Loading label="Loading payments…" /> : null}
      {list.error ? <ErrorBanner error={list.error} onRetry={list.reload} /> : null}
      {list.data && rows.length === 0 ? (
        <EmptyState message="No payments match these filters." />
      ) : null}
      {rows.length > 0 ? (
        <div className="overflow-x-auto">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Receipt</th>
                <th scope="col">Student</th>
                <th scope="col">Invoice</th>
                <th scope="col">Date</th>
                <th scope="col">Mode</th>
                <th scope="col">Reference</th>
                <th scope="col">Amount</th>
                <th scope="col">Status</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((p) => {
                const st = studentById.get(p.student_id);
                const inv = invoiceById.get(p.invoice_id);
                const voided = p.status === 'reversed';
                return (
                  <tr key={p.id} className={voided ? 'opacity-60' : undefined}>
                    <td>
                      {p.receipt_id ? (
                        <button
                          className="min-h-[48px] font-medium text-accentText hover:underline"
                          onClick={() => onReceipt(p.receipt_id as string)}
                        >
                          {p.receipt_number ?? 'Receipt'}
                        </button>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td>
                      <button
                        className="min-h-[48px] text-left hover:underline"
                        onClick={() => onLedger(p.student_id)}
                      >
                        {st?.display_name ?? '—'}
                        <span className="block text-xs text-secondary">
                          {st?.admission_no ?? ''}
                        </span>
                      </button>
                    </td>
                    <td>
                      <button
                        className="min-h-[48px] text-accentText hover:underline"
                        onClick={() => onInvoice(p.invoice_id)}
                      >
                        {inv?.invoice_number ?? 'Invoice'}
                      </button>
                    </td>
                    <td>{fmtDateKolkata(p.paid_on)}</td>
                    <td>{modeLabel(p.mode)}</td>
                    <td>{p.reference ?? '—'}</td>
                    <td className={`font-medium ${voided ? 'line-through' : ''}`}>
                      {fmtINR(p.amount_paise)}
                    </td>
                    <td>
                      <StatusPill status={voided ? 'void' : p.status} />
                      {voided && p.reversal_reason ? (
                        <span className="block text-xs text-secondary">
                          {p.reversal_reason}
                        </span>
                      ) : null}
                    </td>
                    <td>
                      {canWrite && p.status === 'recorded' ? (
                        <Button
                          variant="danger"
                          className={BTN}
                          onClick={() => setReversing(p)}
                        >
                          Reverse
                        </Button>
                      ) : null}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : null}
      {reversing ? (
        <ReasonModal
          title={`Reverse payment ${reversing.receipt_number ?? ''}?`}
          message={`This voids the ${fmtINR(reversing.amount_paise)} ${modeLabel(reversing.mode)} payment and reopens the invoice balance. The payment and its receipt stay in the ledger marked void — nothing is deleted.`}
          confirmLabel="Reverse payment"
          onCancel={() => setReversing(null)}
          onSubmit={async (reason) => {
            await m5Api.reversePayment(reversing.id, reason);
            setReversing(null);
            onChanged('Payment reversed. The receipt is now void and the balance reopened.');
          }}
        />
      ) : null}
    </Card>
  );
}

/* ---------- Fee heads + structures ---------- */

interface StructureFormState {
  editingId: string | null; // null = create (new version)
  gradeId: string;
  termId: string;
  name: string;
  dueDate: string;
  items: { feeHeadId: string; amount: string }[];
  lateFeeEnabled: boolean;
  lateFeeAmount: string;
  lateFeeGraceDays: string;
  isDemo: boolean;
}

function StructuresTab({
  base,
  canWrite,
  onChanged,
}: {
  base: BaseData;
  canWrite: boolean;
  onChanged: (msg: string) => void;
}) {
  const [form, setForm] = useState<StructureFormState | null>(null);
  const [deactivating, setDeactivating] = useState<FeeStructure | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const sorted = [...base.structures].sort(
    (a, b) =>
      (a.grade ?? '').localeCompare(b.grade ?? '') ||
      (a.term ?? '').localeCompare(b.term ?? '') ||
      b.version - a.version,
  );

  const blankForm = (): StructureFormState => ({
    editingId: null,
    gradeId: base.grades[0]?.id ?? '',
    termId: base.terms[0]?.id ?? '',
    name: '',
    dueDate: '',
    items: [{ feeHeadId: base.heads.find((h) => h.status === 'active')?.id ?? '', amount: '' }],
    lateFeeEnabled: false,
    lateFeeAmount: '',
    lateFeeGraceDays: '0',
    isDemo: false,
  });

  const formFrom = (s: FeeStructure, editing: boolean): StructureFormState => ({
    editingId: editing ? s.id : null,
    gradeId: s.grade_id,
    termId: s.term_id,
    name: s.name,
    dueDate: s.due_date,
    items: s.items.map((i) => ({
      feeHeadId: i.fee_head_id,
      amount: paiseToRupeeInput(i.amount_paise),
    })),
    lateFeeEnabled: s.late_fee_enabled,
    lateFeeAmount: s.late_fee_enabled ? paiseToRupeeInput(s.late_fee_amount_paise) : '',
    lateFeeGraceDays: String(s.late_fee_grace_days),
    isDemo: s.is_demo,
  });

  return (
    <div className="space-y-4">
      <FeeHeadsCard base={base} canWrite={canWrite} onChanged={onChanged} />

      <Card
        title="Fee structures"
        actions={
          canWrite ? (
            <Button className={BTN} onClick={() => setForm(blankForm())}>
              New structure
            </Button>
          ) : undefined
        }
      >
        <p className="mb-3 text-sm text-secondary">
          One structure per grade + term, versioned. Creating a structure for a grade + term that
          already has an active one supersedes it — issued invoices keep the version they were
          generated from and never rewrite. Seeded structures are synthetic demo amounts, not the
          school's fee policy.
        </p>
        {base.derivedLookups && canWrite ? (
          <p className="mb-3 rounded-md border border-gold/40 bg-accentSurface px-3 py-2 text-xs text-accentText">
            Note: the Accounts role cannot read the admin grade/term lists, so grade and term
            choices here come from existing fee structures. Creating the first structure for a
            brand-new grade or term needs School Admin (or a backend lookup for Accounts).
          </p>
        ) : null}
        {sorted.length === 0 ? (
          <EmptyState message="No fee structures yet. Create one to start billing." />
        ) : (
          <div className="overflow-x-auto">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Grade</th>
                  <th scope="col">Term</th>
                  <th scope="col">Version</th>
                  <th scope="col">Heads</th>
                  <th scope="col">Total</th>
                  <th scope="col">Due date</th>
                  <th scope="col">Late fee</th>
                  <th scope="col">Status</th>
                  {canWrite ? <th scope="col">Actions</th> : null}
                </tr>
              </thead>
              <tbody>
                {sorted.map((s) => (
                  <tr key={s.id} className={s.status !== 'active' ? 'opacity-60' : undefined}>
                    <td className="font-medium">
                      {s.grade ?? '—'}
                      {s.name ? (
                        <span className="block text-xs font-normal text-secondary">{s.name}</span>
                      ) : null}
                      {s.is_demo ? (
                        <span className="ml-1 rounded-full border border-gold/50 bg-accentSurface px-1.5 py-px text-[10px] font-semibold text-accentText">
                          DEMO
                        </span>
                      ) : null}
                    </td>
                    <td>
                      {s.term ?? '—'}
                      <span className="block text-xs text-secondary">
                        {s.academic_year ?? ''}
                      </span>
                    </td>
                    <td>v{s.version}</td>
                    <td>
                      <ul className="text-xs">
                        {s.items.map((i) => (
                          <li key={i.id}>
                            {i.fee_head ?? i.fee_head_code ?? 'Head'}: {fmtINR(i.amount_paise)}
                          </li>
                        ))}
                      </ul>
                    </td>
                    <td className="font-medium">{fmtINR(s.total_paise)}</td>
                    <td>{fmtDateKolkata(s.due_date)}</td>
                    <td>
                      {s.late_fee_enabled ? (
                        <>
                          {fmtINR(s.late_fee_amount_paise)} after {s.late_fee_grace_days} grace
                          day(s)
                          {s.is_demo ? (
                            <span className="block text-xs text-accentText">
                              Demo configuration — school policy not confirmed
                            </span>
                          ) : null}
                        </>
                      ) : (
                        <span className="text-secondary">Not configured</span>
                      )}
                    </td>
                    <td>
                      <StatusPill status={s.status} />
                    </td>
                    {canWrite ? (
                      <td>
                        <div className="flex flex-wrap gap-1">
                          {s.status === 'active' ? (
                            <>
                              <Button
                                variant="secondary"
                                className={BTN}
                                onClick={() => setForm(formFrom(s, true))}
                              >
                                Edit
                              </Button>
                              <Button
                                variant="danger"
                                className={BTN}
                                onClick={() => setDeactivating(s)}
                              >
                                Deactivate
                              </Button>
                            </>
                          ) : null}
                          <Button
                            variant="ghost"
                            className={BTN}
                            onClick={() => setForm(formFrom(s, false))}
                          >
                            New version from this
                          </Button>
                        </div>
                      </td>
                    ) : null}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {error ? (
          <div className="mt-3">
            <ErrorBanner error={error} />
          </div>
        ) : null}
      </Card>

      {form ? (
        <StructureFormModal
          base={base}
          initial={form}
          onCancel={() => setForm(null)}
          onSaved={(msg) => {
            setForm(null);
            onChanged(msg);
          }}
          onNewVersion={(s) => setForm(formFrom(s, false))}
        />
      ) : null}
      {deactivating ? (
        <ConfirmDialog
          title="Deactivate fee structure?"
          message={`${deactivating.grade ?? ''} ${deactivating.term ?? ''} v${deactivating.version} will become inactive and can no longer generate invoices. Existing invoices are unaffected.`}
          confirmLabel="Deactivate"
          busy={busy}
          onCancel={() => setDeactivating(null)}
          onConfirm={async () => {
            setBusy(true);
            setError(null);
            try {
              await m5Api.deactivateStructure(deactivating.id);
              setDeactivating(null);
              onChanged('Fee structure deactivated.');
            } catch (err) {
              setError(err);
              setDeactivating(null);
            } finally {
              setBusy(false);
            }
          }}
        />
      ) : null}
    </div>
  );
}

function FeeHeadsCard({
  base,
  canWrite,
  onChanged,
}: {
  base: BaseData;
  canWrite: boolean;
  onChanged: (msg: string) => void;
}) {
  const [name, setName] = useState('');
  const [code, setCode] = useState('');
  const [description, setDescription] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const act = async (fn: () => Promise<unknown>, msg: string) => {
    setBusy(true);
    setError(null);
    try {
      await fn();
      onChanged(msg);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card title="Fee heads">
      {base.heads.length === 0 ? (
        <EmptyState message="No fee heads yet." />
      ) : (
        <div className="overflow-x-auto">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Head</th>
                <th scope="col">Code</th>
                <th scope="col">Description</th>
                <th scope="col">Status</th>
                {canWrite ? <th scope="col">Actions</th> : null}
              </tr>
            </thead>
            <tbody>
              {base.heads.map((h) => (
                <tr key={h.id} className={h.status !== 'active' ? 'opacity-60' : undefined}>
                  <td className="font-medium">
                    {h.name}
                    {h.is_demo ? (
                      <span className="ml-1 rounded-full border border-gold/50 bg-accentSurface px-1.5 py-px text-[10px] font-semibold text-accentText">
                        DEMO
                      </span>
                    ) : null}
                  </td>
                  <td>{h.code}</td>
                  <td>{h.description ?? '—'}</td>
                  <td>
                    <StatusPill status={h.status} />
                  </td>
                  {canWrite ? (
                    <td>
                      {h.status === 'active' ? (
                        <Button
                          variant="danger"
                          className={BTN}
                          disabled={busy}
                          onClick={() =>
                            act(
                              () => m5Api.deactivateFeeHead(h.id),
                              `Fee head "${h.name}" deactivated. Issued invoices keep their snapshot.`,
                            )
                          }
                        >
                          Deactivate
                        </Button>
                      ) : (
                        <Button
                          variant="secondary"
                          className={BTN}
                          disabled={busy}
                          onClick={() =>
                            act(
                              () => m5Api.updateFeeHead(h.id, { status: 'active' }),
                              `Fee head "${h.name}" reactivated.`,
                            )
                          }
                        >
                          Reactivate
                        </Button>
                      )}
                    </td>
                  ) : null}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {canWrite ? (
        <div className="mt-3 flex flex-wrap items-end gap-3">
          <Field label="New head name">
            <Input
              className={INP}
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Tuition Fee"
            />
          </Field>
          <Field label="Code">
            <Input
              className={INP}
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="e.g. TUITION"
            />
          </Field>
          <Field label="Description (optional)">
            <Input
              className={INP}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </Field>
          <Button
            className={BTN}
            disabled={busy || !name.trim() || !code.trim()}
            onClick={() =>
              act(async () => {
                await m5Api.createFeeHead({
                  name: name.trim(),
                  code: code.trim(),
                  description: description.trim() || undefined,
                });
                setName('');
                setCode('');
                setDescription('');
              }, 'Fee head created.')
            }
          >
            Add fee head
          </Button>
        </div>
      ) : null}
      {error ? (
        <div className="mt-3">
          <ErrorBanner error={error} />
        </div>
      ) : null}
    </Card>
  );
}

function StructureFormModal({
  base,
  initial,
  onCancel,
  onSaved,
  onNewVersion,
}: {
  base: BaseData;
  initial: StructureFormState;
  onCancel: () => void;
  onSaved: (msg: string) => void;
  onNewVersion: (s: FeeStructure) => void;
}) {
  const [form, setForm] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const editing = form.editingId !== null;
  const activeHeads = base.heads.filter((h) => h.status === 'active');
  const editingStructure = editing
    ? base.structures.find((s) => s.id === form.editingId)
    : undefined;

  const set = (patch: Partial<StructureFormState>) => setForm({ ...form, ...patch });
  const setItem = (idx: number, patch: Partial<StructureFormState['items'][number]>) =>
    set({ items: form.items.map((it, i) => (i === idx ? { ...it, ...patch } : it)) });

  const parsedItems = form.items.map((it) => ({
    feeHeadId: it.feeHeadId,
    paise: parseRupeesToPaise(it.amount),
  }));
  const duplicateHead =
    new Set(parsedItems.map((i) => i.feeHeadId)).size !== parsedItems.length;
  const itemsValid =
    parsedItems.length > 0 &&
    parsedItems.every((i) => i.feeHeadId && i.paise !== null) &&
    !duplicateHead;
  const lateFeePaise = form.lateFeeEnabled ? parseRupeesToPaise(form.lateFeeAmount) : 0;
  const graceDays = Number(form.lateFeeGraceDays);
  const lateFeeValid =
    !form.lateFeeEnabled ||
    (lateFeePaise !== null && lateFeePaise > 0 && Number.isInteger(graceDays) && graceDays >= 0);
  const totalPaise = parsedItems.reduce((sum, i) => sum + (i.paise ?? 0), 0);
  const valid = form.gradeId && form.termId && form.dueDate && itemsValid && lateFeeValid;
  const conflict409 = error instanceof ApiError && error.status === 409;

  const save = async () => {
    if (!valid) return;
    setBusy(true);
    setError(null);
    const payload = {
      grade_id: form.gradeId,
      term_id: form.termId,
      name: form.name.trim(),
      due_date: form.dueDate,
      items: parsedItems.map((i) => ({
        fee_head_id: i.feeHeadId,
        amount_paise: i.paise as number,
      })),
      late_fee_enabled: form.lateFeeEnabled,
      late_fee_amount_paise: form.lateFeeEnabled ? (lateFeePaise as number) : 0,
      late_fee_grace_days: form.lateFeeEnabled ? graceDays : 0,
      is_demo: form.isDemo,
    };
    try {
      if (editing && form.editingId) {
        // Grade/term cannot change on edit (API PATCH has no such fields).
        const { grade_id: _g, term_id: _t, ...patch } = payload;
        await m5Api.updateStructure(form.editingId, patch);
        onSaved('Fee structure updated.');
      } else {
        const created = await m5Api.createStructure(payload);
        onSaved(
          `Fee structure v${created.version} created for ${created.grade ?? ''} ${created.term ?? ''} (${fmtINR(created.total_paise)}). Any previous active version is now superseded.`,
        );
      }
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      title={editing ? 'Edit fee structure' : 'New fee structure (new version)'}
      onCancel={onCancel}
    >
      <div className="space-y-3">
        {!editing ? (
          <p className="text-xs text-secondary">
            If this grade + term already has an active structure, it becomes superseded and this
            becomes the new version. Already-issued invoices do not change.
          </p>
        ) : (
          <p className="text-xs text-secondary">
            Full editing is only possible while no invoices exist from this version. Once invoices
            exist, amount/date/late-fee changes are refused (409) — create a new version instead.
          </p>
        )}
        <div className="grid grid-cols-1 gap-3 min-[480px]:grid-cols-2">
          <Field label="Grade">
            <Select
              className={INP}
              value={form.gradeId}
              disabled={editing}
              onChange={(e) => set({ gradeId: e.target.value })}
              aria-label="Grade"
            >
              <option value="">Select grade…</option>
              {base.grades.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Term">
            <Select
              className={INP}
              value={form.termId}
              disabled={editing}
              onChange={(e) => set({ termId: e.target.value })}
              aria-label="Term"
            >
              <option value="">Select term…</option>
              {base.terms.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Name (optional)">
            <Input
              className={INP}
              value={form.name}
              onChange={(e) => set({ name: e.target.value })}
              placeholder="e.g. Term fees"
            />
          </Field>
          <Field label="Due date">
            <Input
              className={INP}
              type="date"
              value={form.dueDate}
              onChange={(e) => set({ dueDate: e.target.value })}
            />
          </Field>
        </div>

        <div>
          <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-secondary">
            Fee heads (amounts in ₹)
          </p>
          <div className="space-y-2">
            {form.items.map((it, idx) => (
              <div key={idx} className="flex items-end gap-2">
                <div className="flex-1">
                  <Select
                    className={INP}
                    value={it.feeHeadId}
                    onChange={(e) => setItem(idx, { feeHeadId: e.target.value })}
                    aria-label={`Fee head ${idx + 1}`}
                  >
                    <option value="">Select head…</option>
                    {activeHeads.map((h) => (
                      <option key={h.id} value={h.id}>
                        {h.name} ({h.code}){h.is_demo ? ' · DEMO' : ''}
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="w-36">
                  <Input
                    className={INP}
                    inputMode="decimal"
                    value={it.amount}
                    onChange={(e) => setItem(idx, { amount: e.target.value })}
                    placeholder="₹ amount"
                    aria-label={`Amount for head ${idx + 1} in rupees`}
                  />
                </div>
                <Button
                  variant="ghost"
                  className={BTN}
                  disabled={form.items.length <= 1}
                  onClick={() => set({ items: form.items.filter((_, i) => i !== idx) })}
                  aria-label={`Remove head row ${idx + 1}`}
                >
                  Remove
                </Button>
              </div>
            ))}
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <Button
              variant="secondary"
              className={BTN}
              onClick={() =>
                set({ items: [...form.items, { feeHeadId: '', amount: '' }] })
              }
            >
              Add head
            </Button>
            <p className="text-sm text-secondary">
              Total: <strong className="text-ink">{fmtINR(totalPaise)}</strong>
            </p>
            {duplicateHead ? (
              <p className="text-sm text-danger" role="alert">
                The same fee head is listed twice — each head may appear once.
              </p>
            ) : null}
          </div>
        </div>

        <div className="rounded-md border border-outline px-3 py-2">
          <Checkbox
            label="Late fee configured (demo-labelled until the school confirms a late-fee policy)"
            checked={form.lateFeeEnabled}
            onChange={(v) => set({ lateFeeEnabled: v })}
          />
          {form.lateFeeEnabled ? (
            <div className="mt-2 grid grid-cols-1 gap-3 min-[480px]:grid-cols-2">
              <Field label="Late fee amount (₹, flat, once)">
                <Input
                  className={INP}
                  inputMode="decimal"
                  value={form.lateFeeAmount}
                  onChange={(e) => set({ lateFeeAmount: e.target.value })}
                  placeholder="e.g. 500"
                />
              </Field>
              <Field label="Grace days after due date">
                <Input
                  className={INP}
                  type="number"
                  min={0}
                  max={365}
                  value={form.lateFeeGraceDays}
                  onChange={(e) => set({ lateFeeGraceDays: e.target.value })}
                />
              </Field>
            </div>
          ) : (
            <p className="mt-1 text-xs text-secondary">
              Off by default — no late fee is charged unless configured here.
            </p>
          )}
        </div>

        <Checkbox
          label="Demo structure (synthetic amounts, labelled DEMO)"
          checked={form.isDemo}
          onChange={(v) => set({ isDemo: v })}
        />

        {error ? (
          <div>
            <ErrorBanner error={error} />
            {conflict409 && editingStructure ? (
              <Button
                variant="secondary"
                className={`${BTN} mt-2`}
                onClick={() => onNewVersion(editingStructure)}
              >
                Create a new version from this structure instead
              </Button>
            ) : null}
          </div>
        ) : null}

        <div className="flex justify-end gap-2">
          <Button variant="secondary" className={BTN} onClick={onCancel} disabled={busy}>
            Cancel
          </Button>
          <Button className={BTN} disabled={!valid || busy} onClick={save}>
            {busy ? 'Saving…' : editing ? 'Save changes' : 'Create structure'}
          </Button>
        </div>
      </div>
    </Modal>
  );
}

/* ---------- Invoice detail ---------- */

function InvoiceDetail({
  invoiceId,
  canWrite,
  base,
  onBack,
  onChanged,
  onReceipt,
  onLedger,
}: {
  invoiceId: string;
  canWrite: boolean;
  base: BaseData | null;
  onBack: () => void;
  onChanged: (msg: string) => void;
  onReceipt: (receiptId: string) => void;
  onLedger: (studentId: string) => void;
}) {
  const [tick, setTick] = useState(0);
  const detail = useAsync(() => m5Api.invoice(invoiceId), [invoiceId, tick]);
  const inv = detail.data;
  const concessions = useAsync(
    () => (inv ? m5Api.concessions({ student_id: inv.student_id }) : Promise.resolve([])),
    [inv?.student_id, tick],
  );
  const [paying, setPaying] = useState(false);
  const [addingConcession, setAddingConcession] = useState(false);
  const [reasonAction, setReasonAction] = useState<
    | { kind: 'waive' | 'cancel' }
    | { kind: 'reverse'; payment: FeePayment }
    | { kind: 'revoke-concession'; concession: FeeConcession }
    | null
  >(null);

  const refresh = (msg: string) => {
    setTick((t) => t + 1);
    onChanged(msg);
  };

  const open = inv && (inv.status === 'unpaid' || inv.status === 'partially_paid');
  const relevantConcessions = (concessions.data ?? []).filter(
    (c) => c.applied_invoice_id === invoiceId || c.status === 'active',
  );

  return (
    <div className="space-y-4">
      <Button variant="ghost" className={BTN} onClick={onBack}>
        ← Back to fees
      </Button>
      {detail.loading && !inv ? <Loading label="Loading invoice…" /> : null}
      {detail.error ? <ErrorBanner error={detail.error} onRetry={detail.reload} /> : null}
      {inv ? (
        <>
          <Card
            title={`${inv.invoice_number}${inv.is_demo ? ' · DEMO' : ''}`}
            actions={
              <div className="flex items-center gap-2">
                <StatusPill status={inv.status} />
                {inv.is_overdue ? <StatusPill status="overdue" /> : null}
              </div>
            }
          >
            <dl className="grid grid-cols-1 gap-x-6 gap-y-2 min-[480px]:grid-cols-2 text-sm sm:grid-cols-4">
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">
                  Student
                </dt>
                <dd>
                  <button
                    className="min-h-[48px] text-left font-medium text-accentText hover:underline"
                    onClick={() => onLedger(inv.student_id)}
                  >
                    {inv.display_name}
                  </button>
                  <span className="block text-xs text-secondary">
                    {inv.admission_no} · {classOf(inv)}
                  </span>
                </dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">
                  Term
                </dt>
                <dd className="font-medium text-ink">
                  {inv.term ?? '—'}
                  <span className="block text-xs font-normal text-secondary">
                    {inv.academic_year ?? ''} · structure v{inv.structure_version}
                  </span>
                </dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">
                  Due date
                </dt>
                <dd className="font-medium text-ink">{fmtDateKolkata(inv.due_date)}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">
                  Balance due
                </dt>
                <dd className="text-lg font-semibold text-navy">{fmtINR(inv.balance_paise)}</dd>
              </div>
            </dl>
            {inv.waive_reason ? (
              <p className="mt-2 text-sm text-secondary">
                Waived ({fmtINR(inv.waived_paise)}): {inv.waive_reason}
              </p>
            ) : null}
            {inv.cancel_reason ? (
              <p className="mt-2 text-sm text-secondary">Cancelled: {inv.cancel_reason}</p>
            ) : null}

            <div className="mt-3 overflow-x-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Line item (snapshot at generation)</th>
                    <th scope="col">Kind</th>
                    <th scope="col">Amount</th>
                  </tr>
                </thead>
                <tbody>
                  {(inv.lines ?? []).map((line) => (
                    <tr key={line.id}>
                      <td>{line.label}</td>
                      <td>
                        <StatusPill status={line.kind === 'concession' ? 'applied' : 'active'} />
                        <span className="ml-1 text-xs text-secondary">
                          {line.kind === 'concession' ? 'concession' : 'fee head'}
                        </span>
                      </td>
                      <td className={line.amount_paise < 0 ? 'text-success' : undefined}>
                        {fmtINR(line.amount_paise)}
                      </td>
                    </tr>
                  ))}
                  <tr>
                    <td className="font-medium">Subtotal</td>
                    <td />
                    <td className="font-medium">{fmtINR(inv.subtotal_paise)}</td>
                  </tr>
                  {inv.concession_paise > 0 ? (
                    <tr>
                      <td>Concessions</td>
                      <td />
                      <td className="text-success">−{fmtINR(inv.concession_paise)}</td>
                    </tr>
                  ) : null}
                  {inv.late_fee_paise > 0 ? (
                    <tr>
                      <td>Late fee (assessed once, demo configuration)</td>
                      <td />
                      <td>{fmtINR(inv.late_fee_paise)}</td>
                    </tr>
                  ) : null}
                  <tr>
                    <td className="font-semibold">Total</td>
                    <td />
                    <td className="font-semibold">{fmtINR(inv.total_paise)}</td>
                  </tr>
                  <tr>
                    <td>Paid</td>
                    <td />
                    <td>{fmtINR(inv.paid_paise)}</td>
                  </tr>
                  <tr>
                    <td className="font-semibold">Balance</td>
                    <td />
                    <td className="font-semibold">{fmtINR(inv.balance_paise)}</td>
                  </tr>
                </tbody>
              </table>
            </div>

            {canWrite ? (
              <div className="mt-4 flex flex-wrap gap-2">
                {open && inv.balance_paise > 0 ? (
                  <Button className={BTN} onClick={() => setPaying(true)}>
                    Record office payment
                  </Button>
                ) : null}
                {open ? (
                  <>
                    <Button
                      variant="secondary"
                      className={BTN}
                      onClick={() => setAddingConcession(true)}
                    >
                      Add concession
                    </Button>
                    <Button
                      variant="secondary"
                      className={BTN}
                      onClick={() => setReasonAction({ kind: 'waive' })}
                    >
                      Waive balance…
                    </Button>
                  </>
                ) : null}
                {inv.status === 'unpaid' ? (
                  <Button
                    variant="danger"
                    className={BTN}
                    onClick={() => setReasonAction({ kind: 'cancel' })}
                  >
                    Cancel invoice…
                  </Button>
                ) : null}
              </div>
            ) : (
              <p className="mt-3 text-xs text-secondary">
                Read-only for Principal — payment recording, concessions and waivers are done by
                Accounts or School Admin.
              </p>
            )}
            <p className="mt-3 text-xs text-secondary">
              {inv.online_payment.label}. Office payments recorded here issue a receipt; there is
              no online checkout in this build.
            </p>
          </Card>

          <Card title="Concessions for this student">
            {concessions.loading && !concessions.data ? (
              <Loading label="Loading concessions…" />
            ) : concessions.error ? (
              <ErrorBanner error={concessions.error} onRetry={concessions.reload} />
            ) : relevantConcessions.length === 0 ? (
              <EmptyState message="No concessions applied to this invoice and none waiting for the next invoice." />
            ) : (
              <ul className="space-y-2 text-sm">
                {relevantConcessions.map((c) => (
                  <li
                    key={c.id}
                    className="flex flex-wrap items-center gap-2 rounded-md border border-outline px-3 py-2"
                  >
                    <StatusPill status={c.status} />
                    <span className="font-medium text-ink">
                      {c.concession_type === 'percentage'
                        ? `${c.percent_bps / 100}%${c.fee_head ? ` off ${c.fee_head}` : ' off subtotal'}`
                        : `${fmtINR(c.amount_paise)} fixed`}
                    </span>
                    <span className="text-secondary">
                      applied {fmtINR(c.applied_amount_paise)}
                      {c.applied_invoice_id === invoiceId
                        ? ' on this invoice'
                        : c.status === 'active'
                          ? ' — will snapshot onto the next generated invoice'
                          : ''}
                      {' · '}
                      {c.reason}
                    </span>
                    {canWrite && c.status !== 'revoked' ? (
                      <Button
                        variant="danger"
                        className={`${BTN} ml-auto`}
                        onClick={() =>
                          setReasonAction({ kind: 'revoke-concession', concession: c })
                        }
                      >
                        Revoke
                      </Button>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Payments on this invoice">
            {(inv.payments ?? []).length === 0 ? (
              <EmptyState message="No payments recorded yet." />
            ) : (
              <div className="overflow-x-auto">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th scope="col">Receipt</th>
                      <th scope="col">Date</th>
                      <th scope="col">Mode</th>
                      <th scope="col">Reference</th>
                      <th scope="col">Recorded by</th>
                      <th scope="col">Amount</th>
                      <th scope="col">Status</th>
                      {canWrite ? <th scope="col">Actions</th> : null}
                    </tr>
                  </thead>
                  <tbody>
                    {(inv.payments ?? []).map((p) => {
                      const voided = p.status === 'reversed';
                      return (
                        <tr key={p.id} className={voided ? 'opacity-60' : undefined}>
                          <td>
                            {p.receipt_id ? (
                              <button
                                className="min-h-[48px] font-medium text-accentText hover:underline"
                                onClick={() => onReceipt(p.receipt_id as string)}
                              >
                                {p.receipt_number ?? 'Receipt'}
                              </button>
                            ) : (
                              '—'
                            )}
                          </td>
                          <td>{fmtDateKolkata(p.paid_on)}</td>
                          <td>{modeLabel(p.mode)}</td>
                          <td>{p.reference ?? '—'}</td>
                          <td>{p.recorded_by ?? '—'}</td>
                          <td className={`font-medium ${voided ? 'line-through' : ''}`}>
                            {fmtINR(p.amount_paise)}
                          </td>
                          <td>
                            <StatusPill status={voided ? 'void' : p.status} />
                            {voided && p.reversal_reason ? (
                              <span className="block text-xs text-secondary">
                                {p.reversal_reason}
                              </span>
                            ) : null}
                          </td>
                          {canWrite ? (
                            <td>
                              {p.status === 'recorded' ? (
                                <Button
                                  variant="danger"
                                  className={BTN}
                                  onClick={() =>
                                    setReasonAction({ kind: 'reverse', payment: p })
                                  }
                                >
                                  Reverse
                                </Button>
                              ) : null}
                            </td>
                          ) : null}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      ) : null}

      {paying && inv ? (
        <PaymentModal
          invoice={inv}
          onCancel={() => setPaying(false)}
          onDone={(receiptId, replay) => {
            setPaying(false);
            refresh(
              replay
                ? 'That payment was already recorded (idempotent retry) — showing the original receipt, no duplicate was created.'
                : 'Payment recorded and receipt issued.',
            );
            if (receiptId) onReceipt(receiptId);
          }}
        />
      ) : null}
      {addingConcession && inv && base ? (
        <ConcessionModal
          base={base}
          studentId={inv.student_id}
          studentName={inv.display_name}
          termId={inv.term_id}
          onCancel={() => setAddingConcession(false)}
          onDone={() => {
            setAddingConcession(false);
            refresh('Concession added. It applies to the open invoice, capped at the balance.');
          }}
        />
      ) : null}
      {reasonAction && inv ? (
        <ReasonModal
          title={
            reasonAction.kind === 'waive'
              ? `Waive balance on ${inv.invoice_number}?`
              : reasonAction.kind === 'cancel'
                ? `Cancel ${inv.invoice_number}?`
                : reasonAction.kind === 'reverse'
                  ? `Reverse payment ${reasonAction.payment.receipt_number ?? ''}?`
                  : 'Revoke concession?'
          }
          message={
            reasonAction.kind === 'waive'
              ? `The remaining balance of ${fmtINR(inv.balance_paise)} will be waived. The invoice stays in the ledger as waived with your reason; payments already recorded are unaffected.`
              : reasonAction.kind === 'cancel'
                ? 'Only an unpaid invoice with no recorded payments can be cancelled. It stays in the ledger as cancelled with your reason.'
                : reasonAction.kind === 'reverse'
                  ? `This voids the ${fmtINR(reasonAction.payment.amount_paise)} payment and reopens the balance. The payment and receipt stay in the ledger marked void.`
                  : 'The concession effect is removed from the open invoice via a reversing line; the ledger history stays visible. Concessions on closed invoices cannot be revoked.'
          }
          confirmLabel={
            reasonAction.kind === 'waive'
              ? 'Waive balance'
              : reasonAction.kind === 'cancel'
                ? 'Cancel invoice'
                : reasonAction.kind === 'reverse'
                  ? 'Reverse payment'
                  : 'Revoke concession'
          }
          onCancel={() => setReasonAction(null)}
          onSubmit={async (reason) => {
            if (reasonAction.kind === 'waive') {
              await m5Api.waiveInvoice(inv.id, reason);
              refresh('Invoice balance waived.');
            } else if (reasonAction.kind === 'cancel') {
              await m5Api.cancelInvoice(inv.id, reason);
              refresh('Invoice cancelled.');
            } else if (reasonAction.kind === 'reverse') {
              await m5Api.reversePayment(reasonAction.payment.id, reason);
              refresh('Payment reversed; receipt void, balance reopened.');
            } else if (reasonAction.kind === 'revoke-concession') {
              await m5Api.revokeConcession(reasonAction.concession.id, reason);
              refresh('Concession revoked; balance recomputed.');
            }
            setReasonAction(null);
          }}
        />
      ) : null}
    </div>
  );
}

/* ---------- Record manual payment ---------- */

function PaymentModal({
  invoice,
  onCancel,
  onDone,
}: {
  invoice: FeeInvoice;
  onCancel: () => void;
  onDone: (receiptId: string | null, idempotentReplay: boolean) => void;
}) {
  const [amount, setAmount] = useState(paiseToRupeeInput(invoice.balance_paise));
  const [mode, setMode] = useState<'cash' | 'cheque' | 'upi_office' | 'bank_transfer'>('cash');
  const [reference, setReference] = useState('');
  const [paidOn, setPaidOn] = useState(todayKolkata());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  // One idempotency key per form attempt: retries of this submission
  // (double click, network retry) reuse it, so the API returns the
  // original payment instead of recording a duplicate.
  const idempotencyKey = useRef(
    `admin-${invoice.id}-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`,
  );

  const paise = parseRupeesToPaise(amount);
  const amountError =
    amount.trim() === ''
      ? 'Enter an amount.'
      : paise === null
        ? 'Enter a valid amount in rupees (up to 2 decimal places).'
        : paise <= 0
          ? 'Amount must be more than ₹0.'
          : paise > invoice.balance_paise
            ? `Amount exceeds the balance due (${fmtINR(invoice.balance_paise)}). Overpayment is not accepted.`
            : null;
  const dateError =
    paidOn && paidOn > todayKolkata() ? 'Payment date cannot be in the future.' : null;

  const submit = async () => {
    if (paise === null || amountError || dateError) return;
    setBusy(true);
    setError(null);
    try {
      const res = await m5Api.recordPayment({
        invoice_id: invoice.id,
        amount_paise: paise,
        mode,
        reference: reference.trim() || undefined,
        idempotency_key: idempotencyKey.current,
        paid_on: paidOn || undefined,
      });
      onDone(res.receipt_id, res.idempotent_replay);
    } catch (err) {
      // Keep the same idempotency key: if the first attempt actually
      // reached the server, the retry returns the original payment.
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal title={`Record office payment — ${invoice.invoice_number}`} onCancel={onCancel}>
      <div className="space-y-3">
        <p className="text-sm text-secondary">
          {invoice.display_name} ({invoice.admission_no}) · balance due{' '}
          <strong className="text-ink">{fmtINR(invoice.balance_paise)}</strong>. Partial payments
          are allowed; a receipt is issued immediately.
        </p>
        <div className="grid grid-cols-1 gap-3 min-[480px]:grid-cols-2">
          <Field label="Amount (₹)">
            <Input
              className={INP}
              inputMode="decimal"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              aria-label="Payment amount in rupees"
              autoFocus
            />
          </Field>
          <Field label="Mode">
            <Select
              className={INP}
              value={mode}
              onChange={(e) => setMode(e.target.value as typeof mode)}
              aria-label="Payment mode"
            >
              <option value="cash">Cash</option>
              <option value="cheque">Cheque</option>
              <option value="upi_office">UPI (at office)</option>
              <option value="bank_transfer">Bank transfer</option>
            </Select>
          </Field>
          <Field
            label="Reference (optional)"
            hint="Cheque no., UPI transaction id, bank reference…"
          >
            <Input
              className={INP}
              value={reference}
              onChange={(e) => setReference(e.target.value)}
              placeholder="e.g. CHQ-123456"
            />
          </Field>
          <Field label="Paid on" hint="Backdate a cheque received earlier if needed.">
            <Input
              className={INP}
              type="date"
              value={paidOn}
              max={todayKolkata()}
              onChange={(e) => setPaidOn(e.target.value)}
            />
          </Field>
        </div>
        {amountError ? (
          <p className="text-sm text-danger" role="alert">
            {amountError}
          </p>
        ) : paise !== null && paise < invoice.balance_paise ? (
          <p className="text-sm text-secondary">
            Partial payment — {fmtINR(invoice.balance_paise - paise)} will remain due.
          </p>
        ) : null}
        {dateError ? (
          <p className="text-sm text-danger" role="alert">
            {dateError}
          </p>
        ) : null}
        {error ? <ErrorBanner error={error} /> : null}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" className={BTN} onClick={onCancel} disabled={busy}>
            Cancel
          </Button>
          <Button
            className={BTN}
            disabled={busy || Boolean(amountError) || Boolean(dateError)}
            onClick={submit}
          >
            {busy ? 'Recording…' : 'Record payment & issue receipt'}
          </Button>
        </div>
      </div>
    </Modal>
  );
}

/* ---------- Add concession ---------- */

function ConcessionModal({
  base,
  studentId,
  studentName,
  termId,
  onCancel,
  onDone,
}: {
  base: BaseData;
  studentId: string;
  studentName: string;
  termId?: string;
  onCancel: () => void;
  onDone: () => void;
}) {
  const [type, setType] = useState<'fixed' | 'percentage'>('fixed');
  const [amount, setAmount] = useState('');
  const [percent, setPercent] = useState('');
  const [feeHeadId, setFeeHeadId] = useState('');
  const [term, setTerm] = useState(termId ?? '');
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const amountPaise = type === 'fixed' ? parseRupeesToPaise(amount) : null;
  const percentNum = Number(percent);
  const percentBps =
    type === 'percentage' && /^\d+(\.\d{1,2})?$/.test(percent.trim())
      ? Math.round(percentNum * 100)
      : null;
  const valueError =
    type === 'fixed'
      ? amountPaise === null || amountPaise <= 0
        ? 'Enter a concession amount in rupees (more than ₹0).'
        : null
      : percentBps === null || percentBps <= 0 || percentBps > 10000
        ? 'Enter a percentage between 0 and 100 (up to 2 decimal places).'
        : null;
  const valid = !valueError && reason.trim().length > 0;

  const submit = async () => {
    if (!valid) return;
    setBusy(true);
    setError(null);
    try {
      await m5Api.createConcession({
        student_id: studentId,
        term_id: term || undefined,
        fee_head_id: feeHeadId || undefined,
        concession_type: type,
        amount_paise: type === 'fixed' ? (amountPaise as number) : undefined,
        percent_bps: type === 'percentage' ? (percentBps as number) : undefined,
        reason: reason.trim(),
      });
      onDone();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal title={`Add concession — ${studentName}`} onCancel={onCancel}>
      <div className="space-y-3">
        <p className="text-sm text-secondary">
          Applies immediately to the open invoice (capped at the current balance — a concession
          never creates credit), or snapshots onto the next generated invoice. Maker-checker
          approval is not yet enforced; actor, reason and audit are recorded.
        </p>
        <div className="grid grid-cols-1 gap-3 min-[480px]:grid-cols-2">
          <Field label="Type">
            <Select
              className={INP}
              value={type}
              onChange={(e) => setType(e.target.value as typeof type)}
              aria-label="Concession type"
            >
              <option value="fixed">Fixed amount (₹)</option>
              <option value="percentage">Percentage (%)</option>
            </Select>
          </Field>
          {type === 'fixed' ? (
            <Field label="Amount (₹)">
              <Input
                className={INP}
                inputMode="decimal"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="e.g. 2000"
                autoFocus
              />
            </Field>
          ) : (
            <Field label="Percent (%)">
              <Input
                className={INP}
                inputMode="decimal"
                value={percent}
                onChange={(e) => setPercent(e.target.value)}
                placeholder="e.g. 10"
                autoFocus
              />
            </Field>
          )}
          <Field
            label="Fee head (optional)"
            hint={
              type === 'percentage'
                ? 'Percentage of this head only; blank = whole subtotal.'
                : 'Blank = whole invoice.'
            }
          >
            <Select
              className={INP}
              value={feeHeadId}
              onChange={(e) => setFeeHeadId(e.target.value)}
              aria-label="Fee head for concession"
            >
              <option value="">Whole invoice</option>
              {base.heads
                .filter((h) => h.status === 'active')
                .map((h) => (
                  <option key={h.id} value={h.id}>
                    {h.name}
                  </option>
                ))}
            </Select>
          </Field>
          <Field label="Term (optional)" hint="Blank = next open invoice, any term.">
            <Select
              className={INP}
              value={term}
              onChange={(e) => setTerm(e.target.value)}
              aria-label="Term for concession"
            >
              <option value="">Any term (next invoice)</option>
              {base.terms.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        <Field label="Reason (required, audited)">
          <Textarea
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="e.g. Sibling concession approved by Principal"
            rows={3}
          />
        </Field>
        {valueError && (amount || percent) ? (
          <p className="text-sm text-danger" role="alert">
            {valueError}
          </p>
        ) : null}
        {error ? <ErrorBanner error={error} /> : null}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" className={BTN} onClick={onCancel} disabled={busy}>
            Cancel
          </Button>
          <Button className={BTN} disabled={!valid || busy} onClick={submit}>
            {busy ? 'Adding…' : 'Add concession'}
          </Button>
        </div>
      </div>
    </Modal>
  );
}

/* ---------- Reason-required confirm (waive/cancel/reverse/revoke) ---------- */

function ReasonModal({
  title,
  message,
  confirmLabel,
  onCancel,
  onSubmit,
}: {
  title: string;
  message: string;
  confirmLabel: string;
  onCancel: () => void;
  onSubmit: (reason: string) => Promise<void>;
}) {
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const submit = async () => {
    if (!reason.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await onSubmit(reason.trim());
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal title={title} onCancel={onCancel}>
      <div className="space-y-3">
        <p className="text-sm text-secondary">{message}</p>
        <Field label="Reason (required, audited)">
          <Textarea
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Why is this being done?"
            rows={3}
            autoFocus
          />
        </Field>
        {error ? <ErrorBanner error={error} /> : null}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" className={BTN} onClick={onCancel} disabled={busy}>
            Cancel
          </Button>
          <Button
            variant="danger"
            className={BTN}
            disabled={!reason.trim() || busy}
            onClick={submit}
          >
            {busy ? 'Working…' : confirmLabel}
          </Button>
        </div>
      </div>
    </Modal>
  );
}

/* ---------- Student fee ledger ---------- */

function LedgerTab({
  base,
  canWrite,
  studentId,
  setStudentId,
  tick,
  onInvoice,
  onReceipt,
  onChanged,
}: {
  base: BaseData;
  canWrite: boolean;
  studentId: string;
  setStudentId: (id: string) => void;
  tick: number;
  onInvoice: (id: string) => void;
  onReceipt: (receiptId: string) => void;
  onChanged: (msg: string) => void;
}) {
  const [search, setSearch] = useState('');
  const [addingConcession, setAddingConcession] = useState(false);
  const [revoking, setRevoking] = useState<FeeConcession | null>(null);
  const [localTick, setLocalTick] = useState(0);

  const fees = useAsync(
    () => (studentId ? m5Api.studentFees(studentId) : Promise.resolve(null)),
    [studentId, tick, localTick],
  );
  const concessions = useAsync(
    () => (studentId ? m5Api.concessions({ student_id: studentId }) : Promise.resolve([])),
    [studentId, tick, localTick],
  );

  const student = base.students.find((s) => s.id === studentId);
  const filteredStudents = base.students.filter((s) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      s.display_name.toLowerCase().includes(q) ||
      (s.admission_no ?? '').toLowerCase().includes(q)
    );
  });

  type TimelineItem = {
    key: string;
    date: string;
    kind: 'invoice' | 'payment' | 'concession';
    title: string;
    detail: string;
    amountPaise: number | null;
    status: string;
    onClick?: () => void;
  };
  const timeline: TimelineItem[] = [];
  if (fees.data) {
    for (const inv of fees.data.invoices) {
      timeline.push({
        key: `inv-${inv.id}`,
        date: inv.due_date,
        kind: 'invoice',
        title: `Invoice ${inv.invoice_number} (${inv.term ?? 'term'})`,
        detail: `Due ${fmtDateKolkata(inv.due_date)} · paid ${fmtINR(inv.paid_paise)} · balance ${fmtINR(inv.balance_paise)}${inv.is_overdue ? ' · OVERDUE' : ''}`,
        amountPaise: inv.total_paise,
        status: inv.status,
        onClick: () => onInvoice(inv.id),
      });
    }
    for (const p of fees.data.payments) {
      timeline.push({
        key: `pay-${p.id}`,
        date: p.paid_on ?? '',
        kind: 'payment',
        title: `Payment ${p.receipt_number ?? ''} — ${modeLabel(p.mode)}`,
        detail: `${p.reference ? `Ref ${p.reference} · ` : ''}${p.recorded_by ? `recorded by ${p.recorded_by}` : ''}${p.status === 'reversed' ? ` · VOID: ${p.reversal_reason ?? 'reversed'}` : ''}`,
        amountPaise: -p.amount_paise,
        status: p.status === 'reversed' ? 'void' : p.status,
        onClick: p.receipt_id ? () => onReceipt(p.receipt_id as string) : undefined,
      });
    }
  }
  for (const c of concessions.data ?? []) {
    timeline.push({
      key: `con-${c.id}`,
      date: (c.created_at ?? '').slice(0, 10),
      kind: 'concession',
      title: `Concession — ${
        c.concession_type === 'percentage'
          ? `${c.percent_bps / 100}%${c.fee_head ? ` off ${c.fee_head}` : ''}`
          : fmtINR(c.amount_paise)
      }`,
      detail: `${c.reason}${c.status === 'revoked' ? ` · revoked: ${c.revoke_reason ?? ''}` : ''}`,
      amountPaise: -c.applied_amount_paise,
      status: c.status,
    });
  }
  timeline.sort((a, b) => b.date.localeCompare(a.date));

  const refresh = (msg: string) => {
    setLocalTick((t) => t + 1);
    onChanged(msg);
  };

  return (
    <div className="space-y-4">
      <Card title="Student fee ledger">
        <div className="flex flex-wrap items-end gap-3">
          <Field label="Search students">
            <Input
              className={INP}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Name or admission no."
            />
          </Field>
          <Field label="Student">
            <Select
              className={INP}
              value={studentId}
              onChange={(e) => setStudentId(e.target.value)}
              aria-label="Select student for ledger"
            >
              <option value="">Select student…</option>
              {filteredStudents.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.display_name}
                  {s.admission_no ? ` (${s.admission_no})` : ''}
                  {s.grade || s.section
                    ? ` · ${[s.grade, s.section].filter(Boolean).join('-')}`
                    : ''}
                </option>
              ))}
            </Select>
          </Field>
          {canWrite && studentId ? (
            <Button
              variant="secondary"
              className={BTN}
              onClick={() => setAddingConcession(true)}
            >
              Add concession
            </Button>
          ) : null}
        </div>
        {search && filteredStudents.length === 0 ? (
          <EmptyState message="No students match this search." />
        ) : null}
      </Card>

      {!studentId ? (
        <Card>
          <EmptyState message="Select a student to see their invoices, payments, receipts and concessions with the outstanding balance." />
        </Card>
      ) : fees.loading && !fees.data ? (
        <Loading label="Loading student ledger…" />
      ) : fees.error ? (
        <ErrorBanner error={fees.error} onRetry={fees.reload} />
      ) : fees.data ? (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <div className="rounded-lg border border-outline bg-white p-4 shadow-sm">
              <p className="text-xs font-semibold uppercase tracking-wide text-secondary">
                Outstanding balance
              </p>
              <p className="mt-1 text-2xl font-semibold text-navy">
                {fmtINR(fees.data.summary.outstanding_paise)}
              </p>
              <p className="mt-1 text-xs text-secondary">
                {student?.display_name} · {fees.data.admission_no}
              </p>
            </div>
            <div className="rounded-lg border border-outline bg-white p-4 shadow-sm">
              <p className="text-xs font-semibold uppercase tracking-wide text-secondary">
                Open invoices
              </p>
              <p className="mt-1 text-2xl font-semibold text-navy">
                {fees.data.summary.open_invoices}
              </p>
              <p className="mt-1 text-xs text-secondary">
                {fees.data.summary.overdue_count} overdue
              </p>
            </div>
            <button
              className="min-h-[48px] rounded-lg border border-outline bg-white p-4 text-left shadow-sm transition hover:border-gold/60 hover:bg-accentSurface/40 disabled:cursor-default"
              disabled={!fees.data.summary.next_due_invoice_id}
              onClick={() => {
                const id = fees.data?.summary.next_due_invoice_id;
                if (id) onInvoice(id);
              }}
            >
              <p className="text-xs font-semibold uppercase tracking-wide text-secondary">
                Next due
              </p>
              <p className="mt-1 text-2xl font-semibold text-navy">
                {fees.data.summary.next_due_amount_paise !== null
                  ? fmtINR(fees.data.summary.next_due_amount_paise)
                  : '—'}
              </p>
              <p className="mt-1 text-xs text-secondary">
                {fees.data.summary.next_due_date
                  ? `Due ${fmtDateKolkata(fees.data.summary.next_due_date)} — open invoice`
                  : 'Nothing due'}
              </p>
            </button>
            <div className="rounded-lg border border-outline bg-white p-4 shadow-sm">
              <p className="text-xs font-semibold uppercase tracking-wide text-secondary">
                Online payment
              </p>
              <p className="mt-1 text-sm font-medium text-ink">
                {fees.data.online_payment.label}
              </p>
              <p className="mt-1 text-xs text-secondary">
                Students are read-only; guardians pay at the office until a provider is chosen.
              </p>
            </div>
          </div>

          <Card title="Ledger timeline (invoices · payments · concessions)">
            {timeline.length === 0 ? (
              <EmptyState message="No invoices, payments or concessions for this student yet." />
            ) : (
              <ul className="divide-y divide-outline">
                {timeline.map((item) => (
                  <li key={item.key}>
                    <button
                      className="flex min-h-[48px] w-full flex-wrap items-center gap-3 py-2 text-left disabled:cursor-default"
                      disabled={!item.onClick}
                      onClick={item.onClick}
                    >
                      <span className="w-28 shrink-0 text-xs text-secondary">
                        {item.date ? fmtDateKolkata(item.date) : '—'}
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block font-medium text-ink">{item.title}</span>
                        <span className="block text-xs text-secondary">{item.detail}</span>
                      </span>
                      <StatusPill status={item.status} />
                      <span
                        className={`w-32 text-right font-medium ${
                          item.amountPaise !== null && item.amountPaise < 0
                            ? 'text-success'
                            : 'text-ink'
                        } ${item.status === 'void' ? 'line-through opacity-60' : ''}`}
                      >
                        {item.amountPaise !== null ? fmtINR(item.amountPaise) : '—'}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          {(concessions.data ?? []).length > 0 ? (
            <Card title="Concessions">
              <ul className="space-y-2 text-sm">
                {(concessions.data ?? []).map((c) => (
                  <li
                    key={c.id}
                    className="flex flex-wrap items-center gap-2 rounded-md border border-outline px-3 py-2"
                  >
                    <StatusPill status={c.status} />
                    <span className="font-medium text-ink">
                      {c.concession_type === 'percentage'
                        ? `${c.percent_bps / 100}%${c.fee_head ? ` off ${c.fee_head}` : ' off subtotal'}`
                        : `${fmtINR(c.amount_paise)} fixed`}
                    </span>
                    <span className="text-secondary">
                      applied {fmtINR(c.applied_amount_paise)} · {c.reason}
                      {c.status === 'revoked' ? ` · revoked: ${c.revoke_reason ?? ''}` : ''}
                    </span>
                    {canWrite && c.status !== 'revoked' ? (
                      <Button
                        variant="danger"
                        className={`${BTN} ml-auto`}
                        onClick={() => setRevoking(c)}
                      >
                        Revoke
                      </Button>
                    ) : null}
                  </li>
                ))}
              </ul>
            </Card>
          ) : null}
        </>
      ) : null}

      {addingConcession && student ? (
        <ConcessionModal
          base={base}
          studentId={student.id}
          studentName={student.display_name}
          onCancel={() => setAddingConcession(false)}
          onDone={() => {
            setAddingConcession(false);
            refresh('Concession added for the student.');
          }}
        />
      ) : null}
      {revoking ? (
        <ReasonModal
          title="Revoke concession?"
          message="The concession effect is removed from the open invoice via a reversing line; the ledger history stays visible. Concessions on closed invoices cannot be revoked."
          confirmLabel="Revoke concession"
          onCancel={() => setRevoking(null)}
          onSubmit={async (reason) => {
            await m5Api.revokeConcession(revoking.id, reason);
            setRevoking(null);
            refresh('Concession revoked; balance recomputed.');
          }}
        />
      ) : null}
    </div>
  );
}

/* ---------- Receipt (printable) ---------- */

function ReceiptModal({
  receiptId,
  onClose,
}: {
  receiptId: string;
  onClose: () => void;
}) {
  const receipt = useAsync(() => m5Api.receipt(receiptId), [receiptId]);
  const r: Receipt | null = receipt.data;

  const print = () => {
    document.body.classList.add('printing-receipt');
    const cleanup = () => document.body.classList.remove('printing-receipt');
    window.addEventListener('afterprint', cleanup, { once: true });
    window.print();
    // Fallback if afterprint never fires (some browsers).
    setTimeout(cleanup, 1000);
  };

  return (
    <Modal title="Fee receipt" onCancel={onClose}>
      {receipt.loading && !r ? <Loading label="Loading receipt…" /> : null}
      {receipt.error ? <ErrorBanner error={receipt.error} onRetry={receipt.reload} /> : null}
      {r ? (
        <div className="space-y-3">
          <section
            id="receipt-print"
            className="rounded-lg border border-outline bg-white"
            aria-label={`Receipt ${r.receipt_number} for ${r.display_name}`}
          >
            <header className="flex items-center gap-3 border-b-2 border-gold px-5 py-4">
              <LogoTile size={52} />
              <div>
                <h2 className="text-lg font-semibold text-navy">MSD Public School</h2>
                <p className="text-sm text-secondary">
                  Fee receipt{r.academic_year ? ` · ${r.academic_year}` : ''} · synthetic demo
                  data
                </p>
              </div>
              <span className="ml-auto rounded-full border border-gold/50 bg-accentSurface px-2.5 py-0.5 text-xs font-semibold text-accentText">
                DEMO
              </span>
            </header>
            {r.is_void ? (
              <p
                className="border-b border-danger/30 bg-danger/5 px-5 py-2 text-center text-sm font-semibold uppercase tracking-wide text-danger"
                role="alert"
              >
                Void — this payment was reversed
              </p>
            ) : null}
            <dl className="grid grid-cols-1 gap-x-6 gap-y-2 min-[480px]:grid-cols-2 px-5 py-4 text-sm">
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">
                  Receipt no.
                </dt>
                <dd className="font-semibold text-ink">{r.receipt_number}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">
                  Date
                </dt>
                <dd className="font-medium text-ink">{fmtDateKolkata(r.paid_on)}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">
                  Student
                </dt>
                <dd className="font-medium text-ink">
                  {r.display_name}
                  <span className="block text-xs font-normal text-secondary">
                    Admission no. {r.admission_no}
                  </span>
                </dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">
                  Invoice
                </dt>
                <dd className="font-medium text-ink">
                  {r.invoice_number}
                  <span className="block text-xs font-normal text-secondary">
                    Status: {(r.invoice_status ?? '—').replace(/_/g, ' ')}
                    {r.invoice_balance_paise !== null
                      ? ` · balance after payment ${fmtINR(r.invoice_balance_paise)}`
                      : ''}
                  </span>
                </dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">
                  Mode
                </dt>
                <dd className="font-medium text-ink">
                  {modeLabel(r.mode)}
                  {r.reference ? (
                    <span className="block text-xs font-normal text-secondary">
                      Reference: {r.reference}
                    </span>
                  ) : null}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-secondary">
                  Amount received
                </dt>
                <dd
                  className={`text-xl font-semibold text-navy ${r.is_void ? 'line-through' : ''}`}
                >
                  {fmtINR(r.amount_paise)}
                </dd>
              </div>
            </dl>
            <footer className="border-t border-outline px-5 py-3 text-xs text-secondary">
              Issued {fmtDateTimeKolkata(r.issued_at)} · This is a synthetic demo receipt — no
              real money was collected. Online payment is not enabled; office payments only.
            </footer>
          </section>
          <div className="flex justify-end gap-2 print:hidden">
            <Button variant="secondary" className={BTN} onClick={onClose}>
              Close
            </Button>
            <Button className={BTN} onClick={print}>
              Print receipt
            </Button>
          </div>
        </div>
      ) : null}
    </Modal>
  );
}

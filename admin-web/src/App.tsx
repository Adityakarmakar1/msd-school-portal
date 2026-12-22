import { useEffect, useRef, useState } from 'react';
import { roleLabel, useAuth } from './lib/auth';
import type { AdminPage, Role } from './lib/types';
import { Button, Loading, LogoTile, Select } from './components/ui';
import { LoginPage } from './pages/Login';
import { DashboardPage } from './pages/Dashboard';
import { StudentsPage } from './pages/Students';
import { GuardiansPage } from './pages/Guardians';
import { StaffPage } from './pages/Staff';
import { ImportPage } from './pages/Import';
import { AcademicsPage } from './pages/Academics';
import { TimetablePage } from './pages/Timetable';
import { AuditPage } from './pages/Audit';
import { AttendancePage } from './pages/Attendance';
import { NoticesPage } from './pages/Notices';
import { CalendarPage } from './pages/Calendar';
import { HomeworkPage } from './pages/Homework';
import { MarksPage } from './pages/Marks';
import { ReportCardsPage } from './pages/ReportCards';
import { FeesPage } from './pages/Fees';

type PageKey = AdminPage;

const ALL_ADMIN: Role[] = ['school_admin', 'principal', 'accounts'];
// Attendance is 403 for accounts (M3 contract), so its nav item is hidden
// for that role; notices/calendar show the accounts role its scoped inbox.
const NAV: { key: PageKey; label: string; roles: Role[] }[] = [
  { key: 'dashboard', label: 'Dashboard', roles: ALL_ADMIN },
  { key: 'students', label: 'Students', roles: ALL_ADMIN },
  { key: 'guardians', label: 'Guardians', roles: ALL_ADMIN },
  { key: 'staff', label: 'Staff', roles: ALL_ADMIN },
  { key: 'import', label: 'CSV Import', roles: ALL_ADMIN },
  { key: 'academics', label: 'Academic Setup', roles: ALL_ADMIN },
  { key: 'timetable', label: 'Timetable', roles: ALL_ADMIN },
  { key: 'attendance', label: 'Attendance', roles: ['school_admin', 'principal'] },
  // M4 academics are 403 for accounts (like attendance), so hidden there.
  { key: 'homework', label: 'Homework', roles: ['school_admin', 'principal'] },
  { key: 'marks', label: 'Marks', roles: ['school_admin', 'principal'] },
  { key: 'report-cards', label: 'Report Cards', roles: ['school_admin', 'principal'] },
  // M5 finance: accounts + admin full, principal read-only (teacher 403).
  { key: 'fees', label: 'Fees', roles: ALL_ADMIN },
  { key: 'notices', label: 'Notices', roles: ALL_ADMIN },
  { key: 'calendar', label: 'Calendar', roles: ALL_ADMIN },
  { key: 'audit', label: 'Audit Log', roles: ALL_ADMIN },
];

export default function App() {
  const { user, isAdminRole, restoring } = useAuth();
  const [page, setPage] = useState<PageKey>('dashboard');
  const [navOpen, setNavOpen] = useState(false);
  const visibleNav = NAV.filter((item) => user && item.roles.includes(user.active_role));

  // Accounts is the finance operator (M5): land on Fees when signing in or
  // switching into that role. Navigating away afterwards is left alone.
  const prevRole = useRef<Role | null>(null);
  useEffect(() => {
    const role = user?.active_role ?? null;
    if (role !== prevRole.current) {
      prevRole.current = role;
      if (role === 'accounts') setPage('fees');
    }
  }, [user?.active_role]);

  // A role switch can make the open page unavailable (e.g. Attendance as
  // Accounts) — fall back to the dashboard instead of a 403 page.
  useEffect(() => {
    if (user && isAdminRole && !visibleNav.some((item) => item.key === page)) {
      setPage('dashboard');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.active_role, page]);

  if (restoring) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-appbg p-4">
        <Loading label="Restoring your session…" />
      </main>
    );
  }
  if (!user) return <LoginPage />;
  if (!isAdminRole) return <NonAdminNotice />;

  return (
    <div className="flex min-h-screen">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-[60] focus:rounded-md focus:bg-white focus:px-3 focus:py-2 focus:text-sm focus:font-semibold focus:text-ink focus:shadow-lg"
      >
        Skip to main content
      </a>
      {/* Sidebar — 240px navy */}
      {navOpen ? (
        <button
          aria-label="Close navigation"
          className="fixed inset-0 z-40 bg-headerDeep/50 md:hidden print:hidden"
          onClick={() => setNavOpen(false)}
        />
      ) : null}
      <aside
        aria-label="Sidebar"
        className={`fixed inset-y-0 left-0 z-50 flex h-full w-64 shrink-0 flex-col bg-navy text-white transition-transform print:hidden md:sticky md:top-0 md:z-auto md:h-screen md:w-60 md:translate-x-0 ${navOpen ? 'translate-x-0 shadow-2xl' : '-translate-x-full'}`}
      >
        <div className="flex items-center gap-3 border-b border-white/10 px-4 py-4">
          <LogoTile size={44} />
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold leading-tight">MSD School Portal</p>
            <p className="text-xs text-white/75">Admin console</p>
          </div>
        </div>
        <nav className="flex-1 overflow-y-auto px-2 py-3" aria-label="Admin">
          <ul className="space-y-0.5">
            {visibleNav.map((item) => (
              <li key={item.key}>
                <button
                  onClick={() => { setPage(item.key); setNavOpen(false); }}
                  aria-current={page === item.key ? 'page' : undefined}
                  className={`min-h-11 w-full rounded-md px-3 py-2 text-left text-sm transition md:min-h-0 ${
                    page === item.key
                      ? 'bg-gradient-to-r from-goldLight to-gold font-semibold text-onPrimary'
                      : 'text-white/85 hover:bg-white/10 hover:text-white'
                  }`}
                >
                  {item.label}
                </button>
              </li>
            ))}
          </ul>
        </nav>
        <p className="border-t border-white/10 px-4 py-3 text-[11px] leading-relaxed text-white/75">
          M6 build · synthetic demo data only. No real student records.
        </p>
      </aside>

      {/* Main column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar onOpenNav={() => setNavOpen(true)} />
        <main
          id="main-content"
          tabIndex={-1}
          className="mx-auto w-full min-w-0 max-w-7xl flex-1 p-4 sm:p-6 print:max-w-none print:p-0"
        >
          {page === 'dashboard' ? <DashboardPage onNavigate={setPage} /> : null}
          {page === 'students' ? <StudentsPage /> : null}
          {page === 'guardians' ? <GuardiansPage /> : null}
          {page === 'staff' ? <StaffPage /> : null}
          {page === 'import' ? <ImportPage /> : null}
          {page === 'academics' ? <AcademicsPage /> : null}
          {page === 'timetable' ? <TimetablePage /> : null}
          {page === 'attendance' ? <AttendancePage /> : null}
          {page === 'homework' ? <HomeworkPage /> : null}
          {page === 'marks' ? <MarksPage /> : null}
          {page === 'report-cards' ? <ReportCardsPage /> : null}
          {page === 'fees' ? <FeesPage /> : null}
          {page === 'notices' ? <NoticesPage /> : null}
          {page === 'calendar' ? <CalendarPage /> : null}
          {page === 'audit' ? <AuditPage /> : null}
        </main>
      </div>
    </div>
  );
}

function Topbar({ onOpenNav }: { onOpenNav: () => void }) {
  const { user, logout, switchRole } = useAuth();
  const [switching, setSwitching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!user) return null;

  const onSwitch = async (role: Role) => {
    if (role === user.active_role) return;
    setSwitching(true);
    setError(null);
    try {
      await switchRole(role);
    } catch {
      setError('Could not switch role. Please try again.');
    } finally {
      setSwitching(false);
    }
  };

  return (
    <header className="sticky top-0 z-30 flex min-h-16 print:hidden items-center justify-between gap-2 border-b border-outline bg-white px-3 py-2 shadow-sm sm:gap-4 sm:px-6">
      <div className="flex min-w-0 items-center gap-2 sm:gap-3">
        <button
          onClick={onOpenNav}
          aria-label="Open navigation"
          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-md text-xl text-ink hover:bg-slate-100 md:hidden"
        >
          ☰
        </button>
        <p className="truncate text-base font-semibold text-ink">MSD Public School</p>
        <span className="hidden shrink-0 rounded-full border border-gold/50 bg-accentSurface px-2.5 py-0.5 text-xs font-semibold tracking-wide text-accentText sm:inline-block">
          DEMO · synthetic data
        </span>
        {error ? (
          <span className="text-xs text-danger" role="alert">
            {error}
          </span>
        ) : null}
      </div>
      <div className="flex shrink-0 items-center gap-2 sm:gap-3">
        <div className="hidden text-right lg:block">
          <p className="text-sm font-medium leading-tight text-ink">{user.display_name}</p>
          <p className="text-xs leading-tight text-secondary">
            {user.identifier} · {roleLabel(user.active_role)}
          </p>
        </div>
        {user.roles.length > 1 ? (
          <div className="w-32 sm:w-44">
            <Select
              aria-label="Switch active role"
              value={user.active_role}
              disabled={switching}
              onChange={(e) => onSwitch(e.target.value as Role)}
            >
              {user.roles.map((r) => (
                <option key={r} value={r}>
                  Act as {roleLabel(r)}
                </option>
              ))}
            </Select>
          </div>
        ) : null}
        <Button variant="secondary" onClick={() => logout()}>
          Sign out
        </Button>
      </div>
    </header>
  );
}

/** Signed in, but the active role has no admin-console access (teacher/guardian/student). */
function NonAdminNotice() {
  const { user, logout, switchRole } = useAuth();
  const [switching, setSwitching] = useState(false);
  if (!user) return null;
  const adminRoles = user.roles.filter((r) =>
    ['school_admin', 'principal', 'accounts'].includes(r),
  );

  return (
    <main className="flex min-h-screen items-center justify-center bg-gradient-to-br from-headerDeep via-navy to-headerDeep p-4">
      <div className="w-full max-w-md rounded-lg bg-white p-6 text-center shadow-xl">
        <div className="flex justify-center">
          <LogoTile size={64} />
        </div>
        <h1 className="mt-4 text-lg font-semibold text-ink">Admin console is for school staff</h1>
        <p className="mt-2 text-sm text-secondary">
          You are signed in as <strong className="text-ink">{user.display_name}</strong> (
          {user.identifier}) with the role{' '}
          <strong className="text-ink">{roleLabel(user.active_role)}</strong>. This console needs a
          School Admin, Principal or Accounts role. Teachers, guardians and students use the MSD
          mobile app.
        </p>
        {adminRoles.length > 0 ? (
          <div className="mt-4 space-y-2">
            <p className="text-sm text-secondary">You also hold an admin role — switch to continue:</p>
            {adminRoles.map((r) => (
              <Button
                key={r}
                className="w-full"
                disabled={switching}
                onClick={async () => {
                  setSwitching(true);
                  try {
                    await switchRole(r);
                  } finally {
                    setSwitching(false);
                  }
                }}
              >
                Continue as {roleLabel(r)}
              </Button>
            ))}
          </div>
        ) : null}
        <Button variant="secondary" className="mt-4 w-full" onClick={() => logout()}>
          Sign out
        </Button>
      </div>
    </main>
  );
}

import {
  cloneElement,
  isValidElement,
  useEffect,
  useId,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type KeyboardEvent as ReactKeyboardEvent,
  type ReactElement,
  type ReactNode,
  type SelectHTMLAttributes,
} from 'react';
import { ApiError } from '../lib/api';

/* ---------- Buttons / inputs ---------- */

type BtnVariant = 'primary' | 'secondary' | 'danger' | 'ghost';

export function Button({
  variant = 'primary',
  className = '',
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: BtnVariant }) {
  const styles: Record<BtnVariant, string> = {
    primary:
      'bg-gradient-to-r from-goldLight to-gold text-onPrimary font-semibold hover:brightness-105 disabled:opacity-50',
    secondary:
      'bg-white border border-outline text-ink hover:bg-accentSurface/60 disabled:opacity-50',
    danger: 'bg-white border border-danger/40 text-danger hover:bg-danger/5 disabled:opacity-50',
    ghost: 'text-secondary hover:bg-slate-100 disabled:opacity-50',
  };
  return (
    <button
      {...props}
      className={`inline-flex min-h-11 items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-sm transition disabled:cursor-not-allowed sm:min-h-9 ${styles[variant]} ${className}`}
    />
  );
}

/**
 * Labelled form field. When the child is a single form control it gets a
 * generated id wired via htmlFor, and the hint (if any) is linked with
 * aria-describedby — explicit association for assistive tech, not just
 * visual proximity. Composite children (e.g. input + button) keep the
 * wrapping <label>, which still associates implicitly.
 */
export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, '');
  const controlId = `field-${uid}`;
  const hintId = hint ? `field-${uid}-hint` : undefined;
  const isControl =
    isValidElement(children) &&
    (children.type === Input || children.type === Select || children.type === Textarea);
  const control = isControl
    ? cloneElement(children as ReactElement<Record<string, unknown>>, {
        id: (children.props as { id?: string }).id ?? controlId,
        'aria-describedby':
          (children.props as { 'aria-describedby'?: string })['aria-describedby'] ?? hintId,
      })
    : children;
  return (
    <label className="block" htmlFor={isControl ? controlId : undefined}>
      <span className="mb-1 block text-xs font-semibold uppercase tracking-wide text-secondary">{label}</span>
      {control}
      {hint ? (
        <span id={hintId} className="mt-1 block text-xs text-secondary">
          {hint}
        </span>
      ) : null}
    </label>
  );
}

const inputCls =
  'min-h-11 w-full rounded-md border border-outline bg-white px-3 py-2 text-base text-ink placeholder:text-secondary disabled:bg-slate-50 disabled:text-secondary sm:min-h-9 sm:py-1.5 sm:text-sm';

export function Input(props: InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={`${inputCls} ${props.className ?? ''}`} />;
}

export function Select(props: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...props} className={`${inputCls} ${props.className ?? ''}`} />;
}

export function Textarea(props: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea {...props} className={`${inputCls} font-mono ${props.className ?? ''}`} />;
}

export function Checkbox({
  label,
  checked,
  onChange,
  disabled,
}: {
  label: string;
  checked: boolean;
  onChange: (v: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 py-1 text-sm sm:min-h-0">
      <input
        type="checkbox"
        className="h-5 w-5 shrink-0 accent-[#D89A15] sm:h-4 sm:w-4"
        checked={checked}
        disabled={disabled}
        onChange={(e) => onChange(e.target.checked)}
      />
      {label}
    </label>
  );
}

/* ---------- Layout / states ---------- */

export function Card({ title, children, actions }: { title?: string; children: ReactNode; actions?: ReactNode }) {
  return (
    <section className="rounded-lg border border-outline bg-white shadow-sm">
      {title ? (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-outline px-3 py-3 sm:px-4">
          <h2 className="text-sm font-semibold text-ink">{title}</h2>
          {actions}
        </div>
      ) : null}
      <div className="min-w-0 p-3 sm:p-4">{children}</div>
    </section>
  );
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-xl font-semibold text-ink">{title}</h1>
        {subtitle ? <p className="mt-0.5 text-sm text-secondary">{subtitle}</p> : null}
      </div>
      {actions}
    </div>
  );
}

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return (
    <div
      className="flex items-center gap-2 py-8 text-sm text-secondary"
      role="status"
      aria-live="polite"
      aria-busy="true"
    >
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-outline border-t-gold" aria-hidden />
      {label}
    </div>
  );
}

export function EmptyState({ message }: { message: string }) {
  return (
    <p className="py-8 text-center text-sm text-secondary" role="status">
      {message}
    </p>
  );
}

export function ErrorBanner({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const message =
    error instanceof ApiError
      ? error.message
      : error instanceof Error
        ? error.message
        : 'Something went wrong.';
  const fieldErrors = error instanceof ApiError ? Object.entries(error.fieldErrors) : [];
  return (
    <div className="rounded-md border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger" role="alert">
      <p className="font-medium">{message}</p>
      {fieldErrors.length > 0 ? (
        <ul className="mt-1 list-inside list-disc">
          {fieldErrors.map(([field, msg]) => (
            <li key={field}>
              {field}: {msg}
            </li>
          ))}
        </ul>
      ) : null}
      {error instanceof ApiError && error.requestId ? (
        <p className="mt-1 text-xs opacity-80">Reference: {error.requestId}</p>
      ) : null}
      {onRetry ? (
        <Button variant="secondary" className="mt-2" onClick={onRetry}>
          Retry
        </Button>
      ) : null}
    </div>
  );
}

export function ReadOnlyNote({ role }: { role: string }) {
  return (
    <p className="mb-4 rounded-md border border-gold/40 bg-accentSurface px-4 py-2.5 text-sm text-accentText">
      You are signed in as <strong>{role}</strong> — read-only. Write actions are disabled; only a
      School Admin can make changes.
    </p>
  );
}

/* ---------- Pills ---------- */

export function StatusPill({ status }: { status?: string | null }) {
  if (!status) return <span className="text-secondary">—</span>;
  const s = status.toLowerCase();
  const cls =
    s === 'active' || s === 'ok' || s === 'published' || s === 'present' || s === 'submitted' ||
          s === 'approved' || s === 'completed' || s === 'done' || s === 'paid' ||
          s === 'recorded' || s === 'applied'
      ? 'bg-success/10 text-success border-success/30'
      : s === 'pending_activation' || s === 'pending' || s === 'draft' || s === 'duplicate' ||
          s === 'late' || s === 'scheduled' || s === 'not_started' || s === 'unpaid' ||
          s === 'partially_paid'
        ? 'bg-accentSurface text-accentText border-gold/40'
        : s === 'disabled' || s === 'inactive' || s === 'error' || s === 'absent' || s === 'expired' ||
          s === 'overdue' || s === 'reversed' || s === 'failed' || s === 'void'
          ? 'bg-danger/10 text-danger border-danger/30'
          : s === 'locked'
            ? 'bg-navy/10 text-navy border-navy/30'
            : 'bg-slate-100 text-secondary border-outline';
  return (
    <span className={`inline-block rounded-full border px-2 py-0.5 text-xs font-medium ${cls}`}>
      {status.replace(/_/g, ' ')}
    </span>
  );
}

/* ---------- Activation token (shown once) ---------- */

export function TokenPanel({
  token,
  expiresAt,
  personName,
  onDismiss,
}: {
  token: string;
  expiresAt?: string | null;
  personName?: string;
  onDismiss: () => void;
}) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(token);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };
  return (
    <div className="mb-4 rounded-md border border-gold/50 bg-accentSurface px-4 py-3" role="status">
      <p className="text-sm font-semibold text-accentText">
        Activation token{personName ? ` for ${personName}` : ''} — shown once, copy it now
      </p>
      <p className="mt-1 text-xs text-accentText/80">
        Share it with the person so they can set their password in the app. It is single-use
        {expiresAt ? ` and expires ${new Date(expiresAt).toLocaleString()}` : ''}. Re-issuing an
        invite invalidates this token.
      </p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <code className="break-all rounded bg-white px-2 py-1 font-mono text-sm text-ink">{token}</code>
        <Button variant="secondary" onClick={copy}>
          {copied ? 'Copied ✓' : 'Copy'}
        </Button>
        <Button variant="ghost" onClick={onDismiss}>
          Dismiss
        </Button>
      </div>
    </div>
  );
}

/* ---------- Dialog accessibility (Esc, focus trap, focus restore) ---------- */

/**
 * Keyboard/focus behaviour shared by Modal and ConfirmDialog:
 * - initial focus moves into the dialog (first focusable element),
 * - Tab / Shift+Tab cycle within the dialog,
 * - Escape closes (via onCancel),
 * - focus returns to the element that opened the dialog on unmount.
 * Attach the returned ref to the dialog panel element.
 */
export function useDialogA11y(onCancel: () => void) {
  const panelRef = useRef<HTMLDivElement>(null);
  const cancelRef = useRef(onCancel);
  cancelRef.current = onCancel;

  useEffect(() => {
    const previouslyFocused = document.activeElement as HTMLElement | null;
    const panel = panelRef.current;
    const focusables = () =>
      panel
        ? Array.from(
            panel.querySelectorAll<HTMLElement>(
              'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
            ),
          ).filter((el) => el.offsetParent !== null)
        : [];
    // Prefer the first form control (form modals); otherwise the first
    // focusable element — Cancel in ConfirmDialog, the safe default.
    const items = focusables();
    (items.find((el) => /^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName)) ?? items[0] ?? panel)?.focus();

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        cancelRef.current();
        return;
      }
      if (e.key !== 'Tab') return;
      const items = focusables();
      if (items.length === 0) return;
      const first = items[0];
      const last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener('keydown', onKeyDown, true);
    return () => {
      document.removeEventListener('keydown', onKeyDown, true);
      previouslyFocused?.focus?.();
    };
  }, []);

  return panelRef;
}

/**
 * Arrow-key navigation for role="tablist" containers (WAI-APG tabs pattern):
 * Left/Right move between tabs, Home/End jump to first/last; the newly
 * focused tab is activated. Pair with tabIndex={selected ? 0 : -1} on tabs.
 */
export function handleTabListKeyDown(e: ReactKeyboardEvent<HTMLElement>) {
  if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key)) return;
  const tabs = Array.from(
    e.currentTarget.querySelectorAll<HTMLElement>('[role="tab"]:not([disabled])'),
  );
  if (tabs.length === 0) return;
  const current = tabs.indexOf(document.activeElement as HTMLElement);
  if (current === -1) return;
  e.preventDefault();
  const next =
    e.key === 'Home'
      ? 0
      : e.key === 'End'
        ? tabs.length - 1
        : (current + (e.key === 'ArrowRight' ? 1 : -1) + tabs.length) % tabs.length;
  tabs[next].focus();
  tabs[next].click();
}

/* ---------- Confirm dialog ---------- */

export function ConfirmDialog({
  title,
  message,
  confirmLabel = 'Confirm',
  busy,
  onConfirm,
  onCancel,
}: {
  title: string;
  message: string;
  confirmLabel?: string;
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const panelRef = useDialogA11y(onCancel);
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, '');
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-headerDeep/50 sm:items-center sm:p-4">
      <div
        ref={panelRef}
        tabIndex={-1}
        role="alertdialog"
        aria-modal="true"
        aria-labelledby={`dialog-${uid}-title`}
        aria-describedby={`dialog-${uid}-message`}
        className="max-h-[92dvh] w-full overflow-y-auto rounded-t-2xl bg-white p-5 shadow-xl sm:max-w-md sm:rounded-lg"
      >
        <h2 id={`dialog-${uid}-title`} className="text-base font-semibold text-ink">{title}</h2>
        <p id={`dialog-${uid}-message`} className="mt-2 text-sm text-secondary">{message}</p>
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="secondary" onClick={onCancel} disabled={busy}>
            Cancel
          </Button>
          <Button variant="danger" onClick={onConfirm} disabled={busy}>
            {busy ? 'Working…' : confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}

/** Logo always inside a white rounded tile (official logo is never recoloured). */
export function LogoTile({ size = 40 }: { size?: number }) {
  return (
    <span
      className="inline-flex shrink-0 items-center justify-center rounded-lg bg-white p-1"
      style={{ width: size, height: size }}
    >
      <img src="/assets/school-logo.webp" alt="MSD school logo" className="max-h-full max-w-full object-contain" />
    </span>
  );
}

/* ---------- Generic modal (forms / reason prompts) ---------- */

export function Modal({
  title,
  children,
  onCancel,
}: {
  title: string;
  children: ReactNode;
  onCancel: () => void;
}) {
  const panelRef = useDialogA11y(onCancel);
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, '');
  return (
    <div className="fixed inset-0 z-50 flex items-stretch justify-center bg-headerDeep/50 sm:items-center sm:p-4">
      <div
        ref={panelRef}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-labelledby={`dialog-${uid}-title`}
        className="h-full max-h-[100dvh] w-full overflow-y-auto bg-white p-4 shadow-xl sm:h-auto sm:max-h-[90vh] sm:max-w-lg sm:rounded-lg sm:p-5"
      >
        <div className="mb-3 flex items-center justify-between">
          <h2 id={`dialog-${uid}-title`} className="text-base font-semibold text-ink">{title}</h2>
          <Button variant="ghost" onClick={onCancel} aria-label="Close dialog">
            ✕
          </Button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function SuccessBanner({ message }: { message: string }) {
  return (
    <p
      className="mb-4 rounded-md border border-success/30 bg-success/5 px-4 py-2.5 text-sm text-success"
      role="status"
    >
      {message}
    </p>
  );
}

# Pilot checklist — MSD Public School Portal

For a first pilot with **synthetic data only** until the school approves
policies, assets and integrations (`docs/SCHOOL_DECISIONS.md`). No real
student data, no production credentials, no live payments in the pilot
unless every gate below is signed off.

## Before anyone outside the build team sees it

- [ ] Make the GitHub repo private (currently public: logo, PRD and
      synthetic demo accounts are exposed). Owner's call; do it before
      publishing any release.
- [ ] Physical-device pass: install the APK, run the seeded backend,
      set the server URL to the laptop LAN IP, sign in with a synthetic
      demo account, screenshot every role's main screens. (Pending —
      nothing has been eyeballed on a device/browser yet.)
- [ ] Browser pass of admin-web against the seeded backend (login,
      each module, session expiry, rate-limit message).
- [ ] Android M6 hardening delivered (Keystore token storage, cleartext
      restricted, release config, 0.6.0-m6 APK) — **not done yet**;
      current APK is M5 (0.5.0-m5).
- [ ] Decide hosting: domain + TLS for API/admin, Postgres host,
      object storage. Tighten admin CSP `connect-src` to the exact API
      origin and enable HSTS once HTTPS is real.
- [ ] Prove PostgreSQL: run migrations + full backend test suite
      against a real Postgres, then a backup/restore drill on Postgres
      (`backend/scripts/backup.py` / `restore.py`). SQLite drill done
      22 Dec 2026 (408 = 408 rows); Postgres path untested.
- [ ] Set production env correctly: strong `JWT_SECRET` (≥32 chars),
      `MSD_ENV=production`, `MSD_SEED_DEMO` off, explicit
      `MSD_CORS_ORIGINS`. The backend now refuses unsafe production
      config — verify it starts cleanly with the real values.
- [ ] CI: build + tests + dependency/secret scanning on every push
      (none exists yet).

## Pilot cohort & staged rollout

1. **Stage 0 — internal:** build team only, synthetic data, seeded demo
   accounts. Exit: device/browser passes above, no critical/high
   authz or finance defects open.
2. **Stage 1 — school staff preview:** principal + school admin +
   accounts on synthetic data resembling the school's structure (still
   no real student records). Collect policy decisions
   (`docs/SCHOOL_DECISIONS.md`). Exit: written school sign-off on
   policy/content for the modules in scope.
3. **Stage 2 — limited real-data pilot (only after sign-off):** one or
   two classes, guardian links verified by the school's identity
   process, manual fee recording only (online payment stays disabled
   until a provider is chosen and webhook reconciliation is drilled).
   Daily backup + restore spot-check; audit log reviewed weekly.
4. **Stage 3 — wider rollout:** staged by class/role with rollback
   rehearsed (previous APK + DB backup restore). Crash-free
   instrumentation in place before this stage (PRD §14 target ≥99.5% —
   a target to measure, not a current number).

Rollback at any stage: stop the backend, restore the last verified
backup (`restore.py --force`), redeploy the previous build, tell pilot
users what happened and what data (if any) was lost.

## Support & escalation runbook (pilot)

- **First contact:** named pilot coordinator at the school + named
  builder contact; agree hours and channel before Stage 1. (Names are
  the school's/owner's to fill in — not invented here.)
- **Severity:** S1 = data exposure / wrong child's data / money
  recorded wrongly → stop the pilot feature, preserve audit logs,
  escalate same day. S2 = a role cannot complete a core task
  (attendance, marks publish, fee receipt) → workaround + fix before
  next school day. S3 = cosmetic/confusing → log for next release.
- **Every report captures:** role, screen, time (Asia/Kolkata), the
  error reference id shown in the app/admin (backend `request_id`),
  screenshot if possible. Never ask users to share passwords/tokens.
- **Account problems:** school admin reissues activation / revokes
  sessions from the admin console (audited). Suspected compromise:
  revoke sessions first, then investigate from the audit log.
- **Money discrepancies:** do not edit history — reverse with reason
  (audited) and re-record; receipts are sequential and voided, never
  deleted.
- **Backups:** scheduled backup (cron/systemd timer or host feature),
  retention + off-site copy owned by the operator; restore drill
  repeated before each stage and after any schema change.

## Release gate (PRD §14) — current state

| Gate | State |
|---|---|
| No critical/high authz or finance defects | No known ones; authz matrix tests green (91 backend tests). Not independently audited. |
| Crash-free ≥99.5% instrumentation | **Not instrumented** — no crash reporting yet. |
| School sign-off on policy/content | **Not obtained** — see `docs/SCHOOL_DECISIONS.md`. |
| Backup/restore drill | SQLite drill passed 22 Dec 2026; Postgres drill pending a real server. |
| Accessibility | Code-level fixes in admin-web; no WCAG audit, no screen-reader/TalkBack pass. |
| Device/browser verification | Pending owner's screenshot pass. |

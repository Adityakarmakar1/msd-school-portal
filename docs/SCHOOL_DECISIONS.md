# Decisions only the school (and repo owner) can make

Development continues on synthetic data with labelled defaults until
these are answered. Nothing below is invented or assumed in the build;
disabled adapters stay disabled until the relevant decision lands.

## Blocking a real-data pilot

1. **Identity & guardian policy** — how students/guardians/teachers are
   verified and linked; who may approve guardian links; what happens on
   transfer/withdrawal. (No self-registration or self-linking exists.)
2. **Privacy, retention & safeguarding sign-off** — what data is kept,
   for how long, who can export it, consent/notice wording; sign-off
   owners (principal, academic office, accounts, IT/security).
3. **Hosting & domain** — where API/admin/Postgres/object storage run,
   domain + TLS, who owns the accounts and backups.
4. **Repo privacy (owner)** — repo is currently public (logo, PRD,
   synthetic demo accounts exposed). Make it private before any
   release; owner's call.
5. **Hi-res logo** — current logo is 212×188 white-background, used
   unmodified in a white tile. A high-resolution/transparent or vector
   version (and an approved campus photo, if wanted) is needed before
   production.

## Blocking specific features

6. **Payment provider** — gateway choice, settlement owner/account,
   refund/partial-payment/late-fee/concession policy, maker-checker
   rules. Until then: manual payments + receipts only, online Pay
   disabled and labelled. Student fees stay read-only (PRD STU-07).
7. **Fee policy** — fee heads, structures per grade/term, installments,
   waivers. Demo amounts in the seed are labelled demo.
8. **Grade scale & report cards** — bands, weightings, rank policy
   (rank currently unavailable), report-card template/signatories.
   Demo grade bands are labelled demo.
9. **Attendance rules** — denominator, late/leave/lock/correction
   windows and who may unlock.
10. **Academic structure** — academic year, terms, class/section/
    subject setup, timetable ownership; existing ERP/SIS and whether
    this portal is the system of record or an integration layer.
11. **MFA policy** — required for which privileged accounts
    (admin/finance), and the recovery process. (Not implemented yet.)
12. **Push/SMS/email** — Firebase project for FCM push (opaque payloads
    only), SMS/email provider and sender identity, if wanted. Adapters
    are disabled and labelled until then.
13. **Attachments/storage** — whether homework/notice attachments are in
    scope; private bucket + scanning policy. (Currently disabled, no
    storage.)
14. **App distribution** — package name confirmation
    (`in.msdpublicschool.portal` is a placeholder), release signing
    keystore owner, Play Console account, internal-testing vs public
    listing.
15. **Language** — English first; Hindi localisation priority and
    translation owner (P1).
16. **Pilot scope** — which classes/roles first, pilot coordinator and
    support contacts/hours (see `docs/PILOT_CHECKLIST.md`).

# MSD Public School — Android UI/UX & Motion Specification

**Version:** 1.0 · **Status:** Proposed design handoff · **Companion:** MSD_School_Portal_PRD.md  
**Audience:** Android product designer, Kotlin/Jetpack Compose developer, QA engineer, AI coding agent.

## 0. Design contract

Implement the original navy-and-gold MSD Public School visual identity shown in the supplied student collage and the parent / revised teacher collages. The school app should feel refined, tactile, flowing and springy, with restrained liquid-glass-inspired surfaces; it must remain recognizably an Android school portal, not a pixel-identical reproduction of an Apple interface.

The PRD is authoritative for permissions, workflows, statuses and data; this document is authoritative for intended presentation, motion and layout. The companion JSON is the machine-readable baseline for design tokens. Generated collages are visual references, not validated payment ledgers, calendars, production logos or editable design files. Do not hardcode their names, values, dates, phone numbers or marks. Obtain approved crest, campus photograph, school contact and other official assets.

### Implementation order

1. Implement theme, typography, semantic colors, dimensional tokens and motion preferences.
2. Implement a shared app shell and reusable components; validate light/dark and accessibility.
3. Implement authentication and the 3 home screens, then academic, finance, communication and teacher workflow pages.
4. Implement detail, loading, empty, error, offline and permission states; wire real APIs.
5. Connect motion to real UI state, validate screenshot baselines and benchmark on devices.

Do not independently style each screen or add random gradients, decorative labels, badges, rounded rectangles or unnecessary copy. Use original imagery only where it carries meaning (school splash, approved avatars). No four independent UI themes for the roles.

## 1. Foundation tokens

### 1.1 Color system

Use the exact colors below as initial implementation values. Roles share the same tokens. Dark theme is a coordinated alternative, not an inverted image. Contrast must be measured against the actually rendered composite surface; fall back to opaque surfaces if necessary.

| Semantic token | Light | Dark | Use |
|---|---|---|---|
| background | #F5F7FA | #0B1623 | Main app canvas |
| surface | #FFFFFF | #142435 | Cards, fields, plain sheets |
| surfaceSubtle | #F0F3F7 | #1A2D40 | Recessed containers, selected neutral rows |
| surfaceRaised | #FFFFFF | #20364A | Menus, dialogs, elevated panels |
| header | #102A42 | #0B1F33 | Top bar, identity header |
| headerDeep | #0B1F33 | #071522 | Subtle lower header gradient |
| headerText | #FFFFFF | #FFFFFF | Header text/icons |
| headerMuted | #D4E1EE | #D4E1EE | Header secondary information |
| textPrimary | #162234 | #F0F4F8 | Main content |
| textSecondary | #526174 | #B5C4D3 | Supporting labels |
| textMuted | #5C6D80 | #A5B6C8 | Metadata, noncritical hint |
| outline | #E1E6ED | #2E4357 | Decorative card borders |
| interactiveOutline | #7A899B | #8196AB | Input boundaries/focus distinction |
| primary | #D89A15 | #F2B43E | Gold actions, highlights |
| primaryGradientStart | #F4BA35 | #FFD269 | Primary CTA start |
| primaryGradientEnd | #D89A15 | #E5A329 | Primary CTA end |
| onPrimary | #18212D | #18212D | Gold button text/icons |
| accentText | #8A5900 | #FFD17A | Gold-toned text or outline icon with contrast |
| accentSurface | #FFF3D3 | #3C2D16 | Selected cards and tinted action tiles |
| success | #26834D | #76D39A | Green chart/status accent |
| successText | #17633A | #A2E8B9 | Success label |
| successSurface | #E5F6EA | #173A2B | Success pill |
| warning | #AD6500 | #FFD17A | Warning accent |
| warningText | #794600 | #FFE0A0 | Warning label |
| warningSurface | #FFF3D3 | #3C2D16 | Warning pill |
| error | #B42318 | #FFB4AB | Error accent/label |
| errorSurface | #FDE8E7 | #4B2325 | Error pill |
| info | #245E9B | #A6CCFF | Link/information label |
| infoSurface | #E5F0FC | #193654 | Information pill |
| focus | #245E9B | #A6CCFF | 2dp keyboard focus ring |
| scrim | #081523 | #000000 | Scrim base; apply alpha specified below |

Never use gold alone for small text on white. Use accentText instead; use onPrimary on gold CTAs, not white. Chart green, gold and red convey categories only with accompanying labels/icons and numbers. Primary action gradient flows upper-left to lower-right; avoid a gradient on every card. Header gradient is intentionally barely perceptible. All color values are sRGB hex.

### 1.2 Typography

Font family: Roboto (or the approved licensed school font), with system fallback for Devanagari and other supported scripts. Respect system font scale. Do not simulate the typeface of another operating system. Numeric amounts, marks, times and counters use tabular figures when available.

| Token | Size / line height (sp) | Weight | Usage |
|---|---|---|---|
| display | 32 / 38 | 700 | Large percentage or fee total |
| headline | 26 / 32 | 700 | Login/hero heading |
| titleLarge | 22 / 28 | 700 | Dashboard greeting, detail hero |
| titleMedium | 18 / 24 | 600 | Screen heading / section title |
| titleSmall | 16 / 22 | 600 | Card title, row title |
| bodyLarge | 16 / 24 | 400 | Main copy, important fields |
| body | 14 / 20 | 400 | Default app content |
| label | 14 / 20 | 600 | Buttons, field labels, tabs |
| caption | 12 / 16 | 400 | Dates, supporting metadata |
| navLabel | 12 / 16 | 500 or 600 selected | Nav labels |
| micro | 11 / 16 | 500 | Nonessential compact data only |

Text aligns start; amounts align end in comparison rows. Keep a genuine line height and allow wrapping. Titles may use two lines with adaptive height; never shrink font automatically to fit a long name. Do not truncate meaningful instructions or charges. At large scales let chips wrap, cards become vertical, forms expand, and lists flow naturally. No critical label smaller than 12sp.

### 1.3 Layout, dimensions and responsive rules

Reference canvas: 390 × 844 dp portrait, excluding system bars. Typical phone widths: 320–599dp. This is a design reference, not a fixed bitmap coordinate system. Measure available width after system insets, never scale a screenshot.

- Spacing scale: 0/4/8/12/16/20/24/32/40/48/64dp. Screen horizontal gutter 16dp; compact screenshot testing at 320dp may use 12dp. Vertical gap between sections 20dp; between cards 12dp; between label and control 8dp.
- Radius: 8dp small controls/status, 12dp field/row, 16dp compact card, 20dp standard card, 24dp feature card, 28dp rounded sheet, 32dp floating nav, fully rounded pills. Content sheet overlapping navy header: 24dp top corners, overlap 12dp.
- Border: 1dp decorative; 1dp input interactive border or 2dp focus/error if needed. Elevation for static card: 1dp; floating nav: 6dp; top layer/sheet: 12dp. No strong shadow on every row.
- Icons: 24dp navigation, 20dp list, 24–28dp hero, 16dp metadata only. Consistent rounded outline family, 1.75–2dp stroke where custom. Selected nav may use filled variant. Use approved vector assets when applicable.
- Minimum touch/focusable target 48 × 48dp, even where icon itself is 16–24dp. Adjacent actions must not overlap. Text button 48dp high minimum.
- Button heights: primary 52dp; compact secondary 48dp; danger confirmation 52dp. Field min height 56dp excluding external label/helper text. Single line list row min 56dp, two-line 64dp; avatar roster min 64dp.
- Status bar/nav bar: system insets handled natively. Header surface may extend behind status bar; content and gesture targets do not. Use bottom safe area for floating navigation, keyboard and persistent CTA; never overlap the last list item or inline error.
- For 320–359dp or when text scaling requires it, convert 2-column feature cards to 1 column if their content would clip. For 360–599dp, default to 2-column metric grid with 12dp gap. For ≥600dp, use nav rail and max 840dp content pane; list/detail may become two panes for ≥840dp. Forms max 560dp and centered. Do not enlarge avatar and buttons proportionally on tablets.
- Support landscape, split screen, dynamic system insets and keyboard resizing. All scrollable layouts use a single vertical root where feasible; nested horizontal day/subject selectors are permitted.

## 2. App shell and navigation

### 2.1 Header and content sheet

Primary role home header height: 128dp minimum excluding status inset, expands with text size. Horizontal padding 16dp, top 16dp, bottom 24dp. Avatar 48dp circular, 2dp light border; next to it greeting caption and name titleLarge, role/class line caption. Right: notifications icon in 48dp touch target. Home content sheet starts 12dp before header ends; its top corners 24dp. Add 16dp top padding inside sheet; canvas color background.

Standard detail header: 56dp minimum excluding status inset, navy fill, 48dp back affordance and titleMedium; optional 48dp action. Center title when no optional action, or align start when long; two-line expansion at large text scales. Header continues behind OS status bar. Content scrolls independently below. Do not insert the school crest into every header.

### 2.2 Floating bottom navigation (original glass design)

Inset 12dp horizontally and 8dp above bottom safe area. Height 68dp minimum, expands at large text scale; radius 32dp. Four equal slots (at 390dp: inner width 366dp minus 16dp internal pad, ~87.5dp each). Slot content: 24dp icon, 4dp gap, 12sp label, centered; minimum 56dp tall. Selected indicator pill 76dp max width, 42dp height behind icon + part of label only if legible; use tinted pale gold surface or solid opaque fallback. Nonselected icon/text: textSecondary. Selected: accentText; never hide labels.

Student/Parent: Home | Academics | Fees | More. Teacher: Home | Classes | Tasks | More. Distinguish role via actual title and context, not another color theme. Maintain per-tab navigation stack and scroll position. On deep detail, payment checkout, full-screen reader or form, hide bar when needed and provide back/up plus bottom action; no duplicate tabs. Show unread count at top notification icon; never put confidential details in lock-screen push content.

On tablet rail: width 80dp, 48dp targets, icon+label vertically, active marker and expanded content pane.

### 2.3 Primary layout recipes

- **Dashboard:** Home header → optional context chip → 2-column metrics → section title → 1–3 recent actionable rows → quick links as needed → navigation. Keep today and pending items above fold; no fabricated quick stats.
- **List:** Detail header → optional context/filter → semantic section header → rows/cards → loading/end/retry → nav. Lists scroll; pin only context/filter if needed.
- **Detail:** Header → status/title hero → structured content → history/attachments → action (sticky only when natural). Sensitive data uses opaque surface.
- **Form:** Header → selected context → vertically stacked labeled fields → inline validation → confirmation action. Use a persistent bottom CTA with surface and top divider only for longer forms; reserve 16dp body padding plus CTA height and safe inset. Keep keyboard focused input visible.
- **Chart/summary:** Scope selector → headline metric → plot and accessible legend/table → explanatory dates/denominator → actions. Number always visible independent of animation.
- **Fullscreen:** Splash/auth, PDF/file preview, hosted checkout, media picker or secure reauthentication. No app bottom nav.

## 3. Reusable component specification

Use one Compose design-system module, with semantic color, shape, elevation, spacing and typography mapping. The following names are proposed interface names, not existing implemented classes.

| Component | Geometry | Visual / interaction |
|---|---|---|
| MSDPrimaryButton | min 52dp H, radius 14dp, 16dp pad | Gold gradient, dark label, optional 20dp icon, pressed .97 scale, spinner + stable label bounds in loading, disabled opaque neutral |
| MSDSecondaryButton | min 48dp H, radius 12dp | Surface or accentSurface tint, contrast-safe accentText, 1dp border, press response |
| MSDDangerButton | min 52dp H, radius 12dp | Error text/border or solid contrast-safe confirm surface; never use spring overshoot on destructive decision |
| MSDIconButton | 48dp target, 24dp icon | Ripple/tonal highlight, accessible label, optional badge independent |
| MSDField | label above, min 56dp box, 12dp radius, 16dp H pad | Surface, interactiveOutline, 2dp focus/error, supporting/helper line, no placeholder-only labeling; text caret and keyboard appropriate |
| MSDSelectField | same as field | 20dp chevron, opens dialog/sheet; selected value announced; search for long lists |
| MSDSearch | 52dp min, 14dp radius | search icon, clear action, debounced query, empty/results/loading state |
| MSDCard | 20dp radius, 16dp pad, 1dp stroke | Opaque surface, elevation 1dp, no unnecessary gloss; clickable cards support press scale .985 |
| MetricCard | min 116dp H, radius 18dp, 12dp pad | 24dp gold or semantic icon, label, metric 20–24sp bold, optional status line; two or one columns adaptively |
| MSDListRow | 56–72dp min, 12dp padding | 20dp leading icon or 40dp avatar, title + optional caption, trailing value/status/chevron, divider between rows |
| StatusPill | min 24dp high, horizontal 8dp, vertical 4dp | 12sp label and optional 12dp icon; filled semantic surface; if actionable wrap in 48dp target |
| MSDChip | min visual 32dp H, 12dp H pad | 48dp interaction target, selected accentSurface + outline, unselected surface + border; wrap as needed |
| SegmentedControl | min 48dp H, radius 14dp | equal-width options when fit; sliding selection with accentSurface or gold, labels remain readable; wrap/scroll alternative |
| ContextSelector | min 56dp H, radius 16dp | child avatar 40dp or class icon, explicit scope and chevron. Selected child/class preserved and visible |
| MSDCalendar | seven equal columns | weekday labels 12sp; dates 40–48dp visual cells, 48dp target if width allows; if narrow use date-picker/list alternative; selected gold circle; event dots + a11y summary |
| AttendanceRing | 112–144dp diameter, 10dp stroke | starts at top, rounded arc caps and neutral track; center display value + label, legend outside; no fabricated rounding |
| ProgressBar | 8dp H, full radius | neutral track, semantic fill, visible percentage as text; indeterminate only for actual unknown progress |
| Table | 48dp header, 48dp rows minimum | numeric columns end-aligned, header on subtle surface, accessible header/row relationship; narrow layout alternative to horizontal scrolling |
| AttachmentRow | 64dp min, 12dp radius | file icon, name, type/size, status, preview/download/remove action with progress; protect access |
| EmptyState | centered or start-aligned, 48dp icon | short reason and one relevant action, no filler illustration; use copy tied to filters |
| SnackBar | min 48dp, 16dp radius, 16dp margin | concise nonmodal feedback, optional undo/action; place above nav/CTA; important errors inline |
| MSDDialog | 28dp radius, 24dp pad, max 360dp W | title, explanation, actions; content scroll at large scales; scrim 0.40; no forced destructive default |
| MSDBottomSheet | top radius 28dp, 16dp horizontal pad | drag handle 32×4dp with accessible close, 8dp top margin, header + content; snap points content-fit and 90% usable height |
| ShimmerPlaceholder | stable actual content dimensions | neutral subtle track, single slow sweep only while loading; static skeleton under reduced motion |
| NotificationBadge | 16–20dp visual | 99+ cap, not standalone touch target, content description on parent. |
| Divider | 1dp | outline color; only where separation clarifies content |
| FilterBar | 48dp min | optional scrollable chips and title; preserve selected filter; show reset only when active |

### 3.1 State rules (required for all interactive components)

- Rest: normal token styling. Hover is only for pointer devices. Press: visual feedback immediate; selected state remains separate from press.
- Focus: 2dp focus ring with 2dp offset when keyboard/accessibility navigation calls for it. No color-only changes.
- Disabled: neutral opaque surface, clear textual reason where needed; no clicks. Do not rely on alpha of confidential content behind.
- Loading: keep component size; show spinner or progress; block duplicate action, not entire unrelated navigation.
- Error: clear field error near field, focus first failing field after submit, preserve valid entries. Global failure exposes safe retry. Never “success” before server acknowledgement.
- Offline/stale: cached content has timestamp, local drafts marked “Not submitted”. Unauthorized scope shows no old sensitive content. Retry follows PRD authorization rules.
- Selection: check/radio mark or bold label alongside tint. Completion states require semantic status icon/text. Always handle long content, empty values and localization.

## 4. Glass material system

Use glass sparingly: **navigation, context selector, floating menus and transient sheets**. Keep result tables, attendance rows, fee breakdowns, forms and child identity data opaque. Glass is a surface treatment, not a whole-screen effect. No transparent cards that make busy backgrounds visible under important copy.

| Material level | Light recipe | Dark recipe | Blur target | Stroke | Elevation |
|---|---|---|---|---|---|
| GlassNav | white tint .84 over safe background | #142435 tint .88 | 16dp | white .45 light / white .10 dark | 6dp |
| GlassChip | #FFF3D3 tint .90 selected; white .92 neutral | #3C2D16 .92 selected / #142435 .92 neutral | 8dp | accent .20 or white .10 | 1dp |
| GlassSheet | white .94 | #142435 .94 | 20dp | white .35 light / .10 dark | 12dp |
| GlassMenu | white .96 | #20364A .96 | 12dp | outline .70 | 6dp |
| OpaqueCard | surface 1.0 | surface 1.0 | 0 | outline 1.0 | 1dp |

Layer order bottom-to-top: safe non-sensitive backdrop → optional sampled blur → tint → subtle 1dp upper-edge highlight → border → content. Clip all layers to the same radius. Specular highlight: white at .15 light/.07 dark, top-to-bottom fade across upper 20% of material. Use one highlight per surface; no moving reflective streak constantly. For pressed glass, tint opacity increases by .04 (cap 1), scale changes gently. Blur radius is a visual target, not an API guarantee; do not blur content itself. Use static tint and gradient overlay as fallback with identical layout. Do not sample protected student/finance text into glass. Scrim opacity .40 for modal and .32 for nonmodal sheet as appropriate. Disable live blur on low-performance/battery saver/reduced-effects modes. Verify contrast on final composite in both modes.

## 5. Motion design system

### 5.1 Motion tokens

Native spring specifications are **proposed starting values**, measured in Compose-like damping ratio and stiffness units; actual settling time depends on displacement/velocity. Tune on device; do not lock spring duration by truncating animation. Tween transitions use cubic Bézier controls listed here, with milliseconds.

| Token | Type / parameters | Target use |
|---|---|---|
| quick | tween 120ms, (0.2,0,0,1) | focus, selection color, ripple |
| micro | tween 160ms, (0.2,0,0,1) | filters, badge visibility |
| standard | tween 280ms, (0.2,0,0,1) | normal forward/back navigation |
| enter | tween 320ms, (0.16,1,0.3,1) | detail/overlay entrance |
| exit | tween 240ms, (0.4,0,1,1) | dismissal |
| ring | tween 520ms, (0.2,0,0,1) | first meaningful chart reveal |
| springPress | damping 0.78, stiffness 650 | CTA release and small controls |
| springSelection | damping 0.82, stiffness 420 | nav selection, chips |
| springCard | damping 0.78, stiffness 280 | dashboard expansion/context change |
| springSheet | damping 0.86, stiffness 340 | gesture-following sheets |
| springNoOvershoot | damping 1.0, stiffness 500 | errors, sensitive confirmation |
| reducedFade | tween 100ms, linear | accessible optional fade; instantaneous if requested |

Maintain visual continuity from origin to destination. Springs may settle around 300–450ms for normal small transitions; avoid visible oscillation after settlement or overshoot more than 3% of travel. Never animate all cards independently every time the user changes tabs.

### 5.2 Motion choreography

| Interaction | Start / end | Behavior |
|---|---|---|
| Launch/splash | crest alpha 0→1, scale .96→1 | 240ms once after system splash; no artificial delay awaiting animation; static fallback |
| Login → role/home | outgoing fade, incoming y 16→0dp | standard 280ms, role state server-authorized; never animate to unauthorized route |
| Tab change | indicator x old→new | springSelection; icon scale 1→1.04→1; crossfade content ≤160ms, preserve scroll |
| Card press | scale 1→.985 | quick press, springPress release; no hover animation on touch |
| Primary CTA | scale 1→.97, tint +.04 | quick press, springPress release; loading spinner begins immediately, duplicate tapped actions ignored |
| Card → detail | bounds continuity where safe; alpha fade + y 12dp→0 | enter 320ms; fallback standard if source offscreen; only visual safe data shared |
| Back | inverse motion from current destination | standard 280ms; predictive back follows gesture where supported, cancel returns smoothly |
| Child/class change | immediately mask old values, animate new context | 120ms fade out; new data fade in 180ms; never retain wrong child's numbers after switch; loading if new data unavailable |
| Filter selection | indicator position/color | springSelection, content update with micro fade; never rerun charts on each filter unnecessarily |
| Sheet open | translation from bottom, scrim 0→.4 | springSheet; drag follows finger 1:1, release settles to eligible snap point using velocity; visible close |
| Sheet drag | resistance outside snap bounds | clamp overscroll to max 24dp visual; release to valid snap/dismiss by 30% height displacement or downward velocity >1000dp/s (starting parameters; test); protect dirty form |
| Sheet close | y to bottom, scrim .4→0 | exit 240ms; restore prior focus; intercept dirty editor with save/discard |
| Notice badge | alpha 0→1, scale .9→1 | micro once; no repetitive pulse |
| Attendance ring | sweep 0→actual proportion | ring 520ms on first successful load only, numbers immediate; no animation when already cached/reduced motion |
| Attendance selection | check indicator transition | 120ms selection; optional light haptic on change; no auto-submit |
| Homework completion | check icon alpha+scale .9→1 | micro only after confirmed state; returned/late remain distinct |
| Payment result | status icon fade in | no bounce/confetti; verified “Paid” only after authoritative ledger response |
| Error message | inline fade, focus, error outline | 120ms; no shake; no positive haptic |
| Refresh | indicator follows pull distance | 64dp threshold starting target, indeterminate only while network active; finish on response, stationary when reduced motion |
| Loading skeleton | stable dimensions | one slow 1200ms sweep repeated only while loading; stop immediately on response, no shimmer under reduced motion |
| Dialog | alpha 0→1, scale .98→1 | 160ms, no overshoot; focus trap/return |
| Keyboard | system-managed inset transition | preserve focused field and CTA visibility, no independent conflicting animation |

Use haptics only for consequential non-repeating selection/confirmation where device/system preference permits. Do not add haptics to every tap or fill page with bouncing widgets. Use no flashing, large parallax or continuous idle movement.

### 5.3 Performance & accessibility

Use state-driven Compose animations, graphics-layer scale/translation/alpha for small effects, stable list keys and lazy lists. Avoid full screen continuous blur, expensive per-frame layout, huge bitmaps, repeated recomposition, or animation-driven network calls. Rendering implementation may choose a simpler fallback. At 60Hz aim for ~16.7ms frame budget; at 120Hz ~8.3ms, not a promise of device capability. Capture frame timing and jank on a modest physical Android device and modern device. Local feedback P95 under 100ms; avoid blocking actions on decorative animations. Respect system animator-scale/reduced motion; provide app Reduce motion option which replaces spring/displacement/blur animation with instant state or ≤100ms fade, preserves semantics. Also include theme: System/Light/Dark and effects quality: Auto/Reduced.

## 6. Screen-by-screen specifications — shared & student

**Notation:** All pages use 16dp gutters and 12dp card gaps unless stated; measurements are minimums, not fixed heights where dynamic text is present. “CTA” means primary button unless described otherwise. Use actual route authorization and statuses from PRD. Content below fold remains reachable by scrolling. Shared UI appears once across roles.

| ID / screen | Exact layout order and components | Actions / critical states |
|---|---|---|
| A01 Splash | Full navy backdrop, crest 104dp centered above school name headline in white; location caption; approved campus photograph in bottom ~36% with navy overlay and gold curved band only if official identity asset is available. | Native launch, no artificial delay; static background if reduced motion; no mock photos in production. |
| A02 Sign-in | Navy top 140dp + curved 24dp top content sheet; crest 72dp, school name, title 26sp, subtitle 14sp, fields admission/staff/guardian identifier and password, eye icon, CTA, password reset 48dp target. | Keyboard next/done; password hidden; generic errors, loading, offline, account recovery. Login only with authorized credentials; role selector is requested context, not permission grant. |
| A03 Role selection | Back header, title, 3 stacked role cards min 96dp with 28dp role icon, titleSmall, 2-line description and radio indicator; Continue CTA. | Show available roles based on verified account; unavailable options disabled with reason if displayed. Selected gold border + tint + radio. |
| A04 Activation/reset | Standard header; relevant input fields; explanation; CTA; success/timeout state. | Secure school verification, resend cooldown, generic response, reauthenticate as required. |
| A05 Inbox | Header + unread count; All/Unread/category filters; 64–80dp notice rows with title, source/time, badge and unread marker. | Mark read, acknowledge when required, open scoped destination, deep-link safe fallback. |
| S01 Student home | Home header with student avatar/name/class/admission; 2×2 MetricCards attendance, fees if permitted, homework, result; quick rows timetable/notices; latest notice. | Tap each card to scoped detail; hide unauthorized fee metric, adapt grid; date/text of missing data explicit. |
| S02 Attendance | Detail header; month navigation 48dp target; AttendanceRing centered in card with present/absent/leave/late legend; month summary rows; calendar or detailed list; correction support. | Previous/next month; show eligible sessions/attendance policy and freshness; no invented day counts. |
| S03 Fees | Header; balance hero card display amount, term and status; invoice list with fee name, amount/status; receipt history only if allowed. | Read-only student view by default; Pay action only if separately authorized. |
| S04 Timetable | Header + week/day selector; date context; period rows min 68dp with period/time, subject/teacher/room; break divider if appropriate. | Today highlight, substitution/cancel notice, cached date visible. |
| S05 Homework list | Header; segmented Pending/Submitted/Returned/Completed or policy filters; subject/due date rows min 72dp, status + arrow. | Filter/sort, open detail, no assumption that uploaded means submitted. |
| S06 Homework detail/submission | Header; title/subject/due/status; instructions; attachment list; submission history; file/text controls when enabled; CTA Submit. | Permission, validation, upload progress, draft offline, explicit server confirmed submission, late status. |
| S07 Marks & results | Header; exam SelectField; result hero grade and percentage; subject/marks/max/grade table; report card CTA. | Published only, absent/exempt distinct from zero, withheld label; history and correction request. |
| S08 Calendar & events | Header; month controls; calendar grid; agenda rows with date tile 48×56dp, title, time/location. | Select date updates agenda; empty “No events”; date picker fallback; event details. |
| S09 Notices & circulars | Header, All/Academic/Events/Circular filters; rows min 72dp; notice title, date, audience label, unread/ack status. | Open detail, document preview and acknowledge if required; no filler badges. |
| S10 My profile | Identity navy header with avatar 64dp, student name, class ID; white sheet; My Details, Change Password, Notifications, App Settings, Support rows; outlined Logout. | Sensitive edits are requests; confirmation/logout cache cleared. |
| S11 Resources | Header; subject selector; document rows; offline availability chip; preview. | Authorized download with progress, expired access handling. P1. |

## 7. Parent role layouts

Parent navigation is Home / Academics / Fees / More. Persist selected child in an authorized session; identity and scope are visible on each child-specific screen. Switch via accessible bottom sheet, cards with avatar, name, class and radio; shared household notices can be separately tagged. Do not silently merge siblings.

| ID / screen | Layout order | Actions / states |
|---|---|---|
| P01 Parent home | Navy guardian avatar/name; content sheet; ContextSelector “My children” with active child and class; 2×2 metrics (attendance, fees, homework due, notices/progress); latest notices, PTM/leave shortcuts. | Child selector opens linked-child sheet; clear stale child content immediately; no linked child → school-verification support. |
| P02 Attendance | Context chip; reuse S02 with child name, attendance summary, day/absence details and correction request. | Month/filter, safe data; parent cannot edit official attendance. |
| P03 Fees | Context chip; balance hero with INR display and compact Pay CTA; invoice groups with fee name/due/status, 64dp rows; payment history/receipts. | Open invoice, eligible selection, no settlement from redirect. Distinguish payable vs total billed; paid items excluded from due. |
| P04 Checkout review | Header and child context; itemized selected invoices; fee adjustments, total and currency; primary Continue to payment; explanatory note. | Server-order creation, reject stale totals, hosted gateway; no fake UPI/card forms. |
| P05 Payment status & receipt | Header; status icon 64dp + outcome title, verified amount/reference, contextual next action; receipt row only when ledger confirms. | Pending: Check status; Failed: retry only after state verification; Paid: Receipt; no duplicate allocation. |
| P06 Homework monitoring | Context chip, filter tabs, reuse S05; rows with due deadline and child-specific submission state; detail with teacher feedback if released. | Read-only monitoring; no impersonated submission. |
| P07 Academic progress | Context chip; exam SelectField; grade hero; subject table, readable trend chart if comparable assessments; report-card button. | Published records only; no ranking; missing or withheld states explicit. |
| P08 Timetable | Context chip + S04 timetable. | Changes/cancellations, current child. |
| P09 Calendar & events | Context chip if event scope child-specific; S08 calendar, event agenda. | School-wide vs child-specific label, no duplicate event. |
| P10 Leave request history | Header; child selector; Apply for leave CTA; request cards title/date/type, status, reason if appropriate, view details. | Empty state and action; track pending/approved/rejected/withdrawn. |
| P11 Leave form | Child selector; leave type, start/end date, reason field (min 112dp), attachment if required; Submit request CTA. | Date range and overlap validation; draft, server acknowledgment, withdraw eligibility. |
| P12 PTM booking | Header, contextual event card with available period; child and teacher fields; slot grid 2 columns, min 48dp per slot; review and Book appointment CTA. | Available/selected/occupied/expired slots distinct; conflict returns refresh, confirmation/cancel/reschedule, P1. |
| P13 Announcements | S09 list + audience/child tags; detail. | Official notices/acknowledgment; no peer data. |
| P14 Parent messages | Segmented Notices / Messages; safe structured ticket list, staff name/subject/status; conversation detail with composer 56dp min. | Office hours, attachment safeguards, no unmoderated direct student chat; P1. |
| P15 Guardian profile | Navy identity header; linked children cards 64dp; My Details, Account/Settings, Notifications, Support; outlined Logout. | Verified relationship change requests, no admission-number-only linking. |
| P16 Services | More menu categorized by Transport, Library, Certificates, Support if enabled; detail rows with current child and state. | P1, no live tracking without approved scope, no unsupported modules shown. |

## 8. Teacher role layouts

Teacher navigation is Home / Classes / Tasks / More. Never display other class/subject records or staff-unapproved personal details. ContextSelector remains prominent in editable workflows. Prioritize tasks due today and rapid attendance entry.

| ID / screen | Layout order | Actions / states |
|---|---|---|
| T01 Teacher home | Navy staff header; 2×2 metrics assigned classes, next lesson, attendance pending, grading; My Classes row list; Today/Notices shortcuts. | Each card opens appropriate scoped view. Show empty “No periods today” rather than fake lesson. |
| T02 Today's timetable | Header, day/weekly selector; period rows/time, class/subject/location; 20dp icon. On narrow phone use stacked cards rather than tiny 4-column table. | Today highlight, substitutions, open class where authorized. |
| T03 My classes | Header; search and class/section chips; class cards with section, subject(s), roster count and attendance status. | Select class; temporary assignment only during authorized window. |
| T04 Class roster | Class/subject context; search; student rows 64dp min, 40dp avatar/initials and name/roll, trailing chevron. | Open authorized student summary; loading, transferred roster history; no broad contact/fee data. |
| T05 Take attendance | Context selector date/session; summary strip Present/Absent/Late/Leave/Unmarked; “Mark all present” secondary with review; per-student rows 72dp min, status options with label or full selector; sticky Review & submit CTA. | 48dp hit targets; if insufficient width use compact status selector sheet, not tiny circles. Draft/sync/locked/correction; unmarked blocks submission. |
| T06 Attendance review | Scope, date, totals, exception list, confirmation explanation; Submit attendance. | Real counts, confirm transaction once, conflict resolution, correction after lock. |
| T07 Assignments list | Context filter, Active/Draft/Submitted/Closed; rows with title, subject/class, due, status; Create homework CTA. | Open assignment, edit where permitted, no hard delete after submission. |
| T08 Create homework | Class, subject, title, instructions multiline min 120dp, due date/time, submission type, attachments, rubric; Save draft secondary and Preview & publish CTA. | Validate before publish, warn on unsaved changes, show audience preview. |
| T09 Submission review | Assignment header with status counts; filter/search roster submissions; row shows student, submitted time, delay/status; detail preview and rubric/feedback fields. | Save draft/return/release only authorized, failed upload not graded; version history. |
| T10 Marks entry | Exam, class, subject selectors; mark max label; responsive roster with name/roll, numeric input min 72dp, explicit Absent/Exempt selector; sticky Save draft and Submit for review. | Numeric keyboard, per-row errors, never let missing mark appear as 0; autosave state; review by authorized coordinator only. |
| T11 Marks review | Context + completion/error summary; preview marks table, missing/exempt labels; submit or return according to role permissions. | Freeze submitted version, approved publication separate; no teacher implicit publish. |
| T12 Class performance | Context/exam selectors; class-average hero with compared term label; 4–6 column or trend chart; accessible table; non-ranked support list based on school-approved flags. | P1; no speculative punitive ranking; missing/small sample warning; authorized details only. |
| T13 Parent-teacher meetings | Upcoming/Completed tabs; meeting groups by date/class, booking count and details; Schedule new PTM CTA if authorized. | P1; slot conflicts, availability, cancel/reschedule policy. |
| T14 Notices/messages | School Notices / Parent Messages tabs; rows grouped by category; official inbox and moderated threads. | Notice review, safe parent contact, escalation, separate private staff notes; P1 messages. |
| T15 Teacher profile | Navy staff identity header, 64dp avatar, teacher role/ID; My Details, My Classes, Change Password, Notifications, App Settings, Support, Logout. | Role-specific access; profile corrections via admin. |
| T16 Teacher services | Staff leave, lesson plans, resources, substitute assignments if enabled; list/detail forms. | P1; no payroll in scope. |

## 9. Detail flows not depicted in every collage

Design explicitly, not by improvisation:

- **Notice/event detail:** header, title 22sp, publication date/audience, body paragraphs, attachments, acknowledgement button if required. Show edition updated date only if meaningful.
- **File/PDF preview:** fullscreen title bar, file name, close/back, page progress/zoom where supported, download/share only if permitted; expired/unauthorized state never shows cached protected preview. Provide accessible alternative where possible.
- **Settings:** grouped 56dp rows with System/Light/Dark theme, Reduce motion, Effects quality Auto/Reduced, language, notification controls and support. Use switch with 48dp target and descriptive label. No settings that bypass school authorization.
- **Account/support:** editable and official records differentiated. Support category, subject, details, attachment, consent where needed, submit and status history. Recovery states do not expose account existence.
- **No access:** lock icon, plain-language explanation and dashboard/back; no leaked record details. **Offline:** compact banner above scroll, last synced timestamp and retry. **Session expiry:** secure sign-in; do not present protected cache while permission unknown. **Empty:** correct scope and filter, one relevant next action.
- **Admin web companion:** PRD covers admin responsibilities. Reuse shared typography/semantic colors but desktop tables, 240dp sidebar, 64dp toolbar, accessible dense forms and audit history. A full admin desktop pixel-layout implementation spec is future scope; no mockup was requested for it.

## 10. Android implementation handoff

Suggested module split: design-system (Theme/Tokens/Components/Motion), app-shell (navigation, app bars, role switch), feature-auth, student-home, parent-home, teacher-home, attendance, timetable, homework, results, finance, notices, calendar, services and profile. Keep role-specific UI outside generic tokens; reusable detail components derive permitted actions from server state. Build screens from composables with parameterized data and explicit state; no hardcoded demo values. Preview synthetic states in isolation.

Map JSON tokens to typed Kotlin values; keep all dp values in a dimension set and sp values in type styles. Do not directly import external JSON as trusted UI policy: validate/build constants and test. Color tokens and shape aliases must remain semantic, not arbitrary literal colors repeated per screen. Motion preferences are a single app-level state; system changes propagate consistently. Use responsive layout and system insets; choose static tint if a safe blur implementation is unavailable or performance fails. Suggested move/scale animations are visual presentation only; network actions belong in state/repository logic.

### Component-state review matrix

Each component/screen preview must render default, loading, error, empty, disabled or unauthorized when meaningful, dark mode, reduced motion, and text expansion. For data screens test populated/cache/no network/retry/permission changes. For forms test keyboard, validation, submitting, conflict and server success. No duplicate action while request in flight. For child scope, screen key uses active role/child context; clear outdated personal data before transition.

### Suggested snapshot targets

Capture baseline snapshots at 390 × 844dp and 320 × 740dp, tablet 800 × 1200dp, landscape 844 × 390dp, font scale 1.0/1.3/2.0 where device permits, English and Hindi if enabled, light/dark. Compare normalized screen layout to official student collage and approved parent/teacher concepts; do not compare phone frame/status bar pixel art or fictional data. Screenshot tests verify alignment and clipping; manual tests verify motion, gestures and TalkBack.

## 11. Acceptance checklist

- [ ] All three roles use one visual system; school navy/gold, original crest and approved assets only.
- [ ] No random card colors, default unthemed Material controls, tiny text, wrong child data, or unlabelled icons.
- [ ] Minimum 48dp touch targets, readable text, keyboard/focus handling, high contrast including composite glass surfaces; measure 4.5:1 normal text and 3:1 for large text and meaningful UI boundaries where applicable.
- [ ] Chart legends, status labels, table alternatives and TalkBack labels express data without reliance on color.
- [ ] Compose previews show all role/filter/empty/loading/error/permission/cache states; responsive and font scaling do not clip.
- [ ] Floating nav and sticky CTA never obscure content/keyboard/system bars; tab stacks and form drafts restore safely.
- [ ] Glass degrades gracefully to opaque material with identical geometry; no protected content visible through sampling.
- [ ] Motion follows specified token families; spring settling is damped and measured; reduced motion removes nonessential displacement/bounce/shimmer.
- [ ] Payment, attendance, marks and submissions show success only from authoritative backend; no confusing simulated payment or draft-to-confirmed UI.
- [ ] Real authentication and object-level scope tests pass; no cross-child data flashes during transitions.
- [ ] Screen timings and jank tested on baseline and recent physical Android hardware; no continuous expensive blur.
- [ ] School staff and guardian/teacher pilot approve labels, locale, iconography and high-priority flows before production.

**Final handoff:** This companion specifies implementation-ready intent and starting parameters. It is not a measured, pixel-perfect Figma file, an Android APK, an animation prototype or a guarantee of UI performance. Use the existing collages to compare visual direction; tune exact glass effects and springs against physical-device benchmarks and design acceptance. Follow the PRD for feature priority, authorization and school policy.

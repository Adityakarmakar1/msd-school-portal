package `in`.msdpublicschool.portal

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Assignment
import androidx.compose.material.icons.automirrored.outlined.MenuBook
import androidx.compose.material.icons.outlined.AccountBalanceWallet
import androidx.compose.material.icons.outlined.CalendarMonth
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.automirrored.outlined.EventNote
import androidx.compose.material.icons.outlined.Groups
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material.icons.outlined.PushPin
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import `in`.msdpublicschool.portal.designsystem.MsdAttendanceRing
import `in`.msdpublicschool.portal.designsystem.MsdCard
import `in`.msdpublicschool.portal.designsystem.MsdListRow
import `in`.msdpublicschool.portal.designsystem.MsdPrimaryButton
import `in`.msdpublicschool.portal.designsystem.MsdRadius
import `in`.msdpublicschool.portal.designsystem.MsdSecondaryButton
import `in`.msdpublicschool.portal.designsystem.MsdSectionTitle
import `in`.msdpublicschool.portal.designsystem.MsdStatusPill
import `in`.msdpublicschool.portal.designsystem.MsdThemeTokens
import `in`.msdpublicschool.portal.designsystem.PillTone
import kotlinx.coroutines.launch
import java.time.LocalDate

/** Sub-screens pushed over the tab shell. */
sealed interface Route {
    data object Notices : Route
    data class NoticeDetail(val notice: Notice) : Route
    data object Notifications : Route
    data object Calendar : Route
    data object AttendanceView : Route
    data class Register(val sectionId: String, val classLabel: String, val date: String) : Route
    data object Fees : Route
    data object Academics : Route
}

// ---------------------------------------------------------------- Notices

@Composable
fun NoticesScreen(state: PortalState, onOpen: (Notice) -> Unit) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    var notices by remember { mutableStateOf<List<Notice>?>(null) }
    var unread by remember { mutableStateOf(0) }
    var cachedAt by remember { mutableStateOf<Long?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(true) }

    suspend fun load() {
        loading = true
        try {
            val raw = state.api.requestRaw("GET", "/v1/notices")
            val obj = Json.parseObject(raw)
            notices = obj.arr("notices").mapNotNull { it.asObj() }.map(::parseNotice)
            unread = obj.intOr("unread_count")
            cachedAt = null
            error = null
            state.store.cacheNotices(state.cacheOwner, raw)
        } catch (e: SessionExpiredException) {
            state.onSessionExpired()
        } catch (e: Exception) {
            val cached = state.store.cachedNotices(state.cacheOwner)
            if (cached != null) {
                try {
                    val obj = Json.parseObject(cached.first)
                    notices = obj.arr("notices").mapNotNull { it.asObj() }.map(::parseNotice)
                    unread = obj.intOr("unread_count")
                    cachedAt = cached.second
                } catch (ignored: Exception) { /* fall through to error */ }
            }
            error = e.message
        } finally {
            loading = false
        }
    }

    LaunchedEffect(Unit) { load() }

    DetailHeader("Notices", if (unread > 0) "$unread unread" else "School notice inbox")
    ContentSheet {
        RefreshRow("Latest from the school office", loading) { scope.launch { load() } }
        Spacer(Modifier.height(8.dp))
        if (cachedAt != null) {
            OfflineBanner(cachedAt!!, error) { scope.launch { load() } }
            Spacer(Modifier.height(12.dp))
        }
        when {
            loading && notices == null -> LoadingCard("Loading notices…")
            notices == null -> ErrorCard(error ?: "Could not load notices.") { scope.launch { load() } }
            notices!!.isEmpty() -> EmptyCard(
                Icons.Outlined.Notifications, "No notices",
                "There are no notices for you right now.",
            )
            else -> MsdCard {
                Column {
                    notices!!.forEach { notice ->
                        NoticeRow(notice) { onOpen(notice) }
                    }
                }
            }
        }
        Spacer(Modifier.height(8.dp))
        Text(
            "Tap a notice to read it. Notices marked \"acknowledge\" ask you to confirm you have seen them.",
            style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
        )
    }
}

@Composable
fun NoticeRow(notice: Notice, onClick: () -> Unit) {
    val colors = MsdThemeTokens.colors
    Row(
        Modifier.fillMaxWidth().heightIn(min = 64.dp).clickable(onClick = onClick)
            .padding(vertical = 8.dp)
            .semantics {
                contentDescription = "Notice: ${notice.title}" +
                    (if (notice.isRead) "" else ", unread") +
                    (if (notice.pinned) ", pinned" else "")
            },
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(
            Modifier.size(40.dp).clip(RoundedCornerShape(MsdRadius.field))
                .background(if (notice.isRead) colors.surfaceSubtle else colors.accentSurface),
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                if (notice.pinned) Icons.Outlined.PushPin else Icons.Outlined.Notifications,
                contentDescription = null,
                tint = if (notice.isRead) colors.textMuted else colors.accentText,
                modifier = Modifier.size(20.dp),
            )
        }
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text(
                notice.title,
                style = MaterialTheme.typography.titleSmall,
                color = colors.textPrimary,
                fontWeight = if (notice.isRead) FontWeight.Normal else FontWeight.Bold,
            )
            Text(
                listOfNotNull(
                    notice.category.replaceFirstChar { it.uppercase() },
                    notice.audienceLabel,
                    formatDate(notice.publishedAt),
                ).filter { it.isNotBlank() }.joinToString(" · "),
                style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
            )
        }
        Spacer(Modifier.width(8.dp))
        when {
            notice.requiresAck && notice.acknowledgedAt == null ->
                MsdStatusPill("Acknowledge", PillTone.Warning)
            !notice.isRead -> MsdStatusPill("New", PillTone.Warning)
            notice.pinned -> MsdStatusPill("Pinned", PillTone.Accent)
        }
        Text("›", style = MaterialTheme.typography.titleLarge, color = colors.textMuted)
    }
}

@Composable
fun NoticeDetailScreen(state: PortalState, initial: Notice, onBack: () -> Unit) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    var notice by remember(initial.id) { mutableStateOf(initial) }
    var actionError by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }

    LaunchedEffect(initial.id) {
        if (!initial.isRead) {
            try {
                val updated = state.api.post("/v1/notices/${initial.id}/read")
                notice = parseNotice(updated)
            } catch (e: SessionExpiredException) {
                state.onSessionExpired()
            } catch (e: Exception) {
                // Reading locally still works; the server copy stays unread.
                actionError = "Could not mark this notice as read on the server. " +
                    "It will still show as unread in your inbox."
            }
        }
    }

    DetailHeader("Notice", notice.audienceLabel, onBack = onBack)
    ContentSheet {
        MsdCard {
            Column {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    MsdStatusPill(notice.category.replaceFirstChar { it.uppercase() }, PillTone.Info)
                    if (notice.pinned) {
                        Spacer(Modifier.width(8.dp))
                        MsdStatusPill("Pinned", PillTone.Accent)
                    }
                    if (notice.isExpired) {
                        Spacer(Modifier.width(8.dp))
                        MsdStatusPill("Expired", PillTone.Neutral)
                    }
                }
                Spacer(Modifier.height(12.dp))
                Text(notice.title, style = MaterialTheme.typography.headlineMedium, color = colors.textPrimary)
                Spacer(Modifier.height(6.dp))
                Text(
                    listOfNotNull(notice.author, formatDateTime(notice.publishedAt))
                        .filter { it.isNotBlank() }.joinToString(" · "),
                    style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                )
                Spacer(Modifier.height(14.dp))
                Text(
                    notice.body.ifBlank { "No further details in this notice." },
                    style = MaterialTheme.typography.bodyLarge, color = colors.textPrimary,
                )
            }
        }
        if (actionError != null) {
            Spacer(Modifier.height(12.dp))
            ErrorCard(actionError!!)
        }
        if (notice.requiresAck) {
            Spacer(Modifier.height(12.dp))
            if (notice.acknowledgedAt != null) {
                MsdCard {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Outlined.CheckCircle, contentDescription = null, tint = colors.successText, modifier = Modifier.size(22.dp))
                        Spacer(Modifier.width(10.dp))
                        Text(
                            "Acknowledged on ${formatDateTime(notice.acknowledgedAt)}",
                            style = MaterialTheme.typography.bodyMedium, color = colors.textPrimary,
                        )
                    }
                }
            } else {
                MsdPrimaryButton(
                    text = if (busy) "Acknowledging…" else "I have read this notice",
                    enabled = !busy,
                    onClick = {
                        busy = true
                        actionError = null
                        scope.launch {
                            try {
                                notice = parseNotice(state.api.post("/v1/notices/${notice.id}/ack"))
                            } catch (e: SessionExpiredException) {
                                state.onSessionExpired()
                            } catch (e: Exception) {
                                actionError = e.message ?: "Could not acknowledge. Please retry."
                            } finally {
                                busy = false
                            }
                        }
                    },
                )
                Spacer(Modifier.height(8.dp))
                Text(
                    "Acknowledging only confirms you have seen this notice.",
                    style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                )
            }
        }
    }
}

// ------------------------------------------------------------ Notifications

@Composable
fun NotificationsScreen(state: PortalState, onBack: () -> Unit) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    var items by remember { mutableStateOf<List<AppNotification>?>(null) }
    var unread by remember { mutableStateOf(0) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(true) }

    suspend fun load() {
        loading = true
        try {
            val obj = state.api.get("/v1/notifications")
            items = obj.arr("notifications").mapNotNull { it.asObj() }.map(::parseNotification)
            unread = obj.intOr("unread_count")
            error = null
        } catch (e: SessionExpiredException) {
            state.onSessionExpired()
        } catch (e: Exception) {
            error = e.message
        } finally {
            loading = false
        }
    }

    LaunchedEffect(Unit) { load() }

    DetailHeader("Notifications", if (unread > 0) "$unread unread" else "Your in-app inbox", onBack = onBack)
    ContentSheet {
        RefreshRow("In-app alerts (push is not enabled yet)", loading) { scope.launch { load() } }
        Spacer(Modifier.height(8.dp))
        if (unread > 0) {
            MsdSecondaryButton("Mark all as read", onClick = {
                scope.launch {
                    try {
                        state.api.post("/v1/notifications/read-all")
                        load()
                    } catch (e: SessionExpiredException) {
                        state.onSessionExpired()
                    } catch (e: Exception) {
                        error = e.message
                    }
                }
            })
            Spacer(Modifier.height(12.dp))
        }
        when {
            loading && items == null -> LoadingCard("Loading notifications…")
            items == null -> ErrorCard(error ?: "Could not load notifications.") { scope.launch { load() } }
            items!!.isEmpty() -> EmptyCard(
                Icons.Outlined.Notifications, "No notifications",
                "Alerts about attendance, notices and events will appear here.",
            )
            else -> MsdCard {
                Column {
                    items!!.forEach { item ->
                        MsdListRow(
                            title = item.title,
                            subtitle = listOf(item.body, formatDateTime(item.createdAt))
                                .filter { it.isNotBlank() }.joinToString("\n"),
                            icon = Icons.Outlined.Notifications,
                            pill = if (!item.isRead) "New" to PillTone.Warning else null,
                            onClick = if (item.isRead) null else {
                                {
                                    scope.launch {
                                        try {
                                            state.api.post("/v1/notifications/${item.id}/read")
                                            load()
                                        } catch (e: SessionExpiredException) {
                                            state.onSessionExpired()
                                        } catch (e: Exception) {
                                            error = e.message
                                        }
                                    }
                                }
                            },
                        )
                    }
                }
            }
        }
        if (error != null && items != null) {
            Spacer(Modifier.height(12.dp))
            ErrorCard(error!!) { scope.launch { load() } }
        }
        Spacer(Modifier.height(8.dp))
        Text(
            "Push notifications are not enabled in this build — this inbox is the record.",
            style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
        )
    }
}

// ----------------------------------------------------------------- Calendar

@Composable
fun CalendarScreen(state: PortalState) {
    val scope = rememberCoroutineScope()
    var events by remember { mutableStateOf<List<CalendarEvent>?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(true) }

    suspend fun load() {
        loading = true
        try {
            // Server default range: today + 30 days, audience-scoped.
            val obj = state.api.get("/v1/calendar/events")
            events = obj.arr("events").mapNotNull { it.asObj() }.map(::parseCalendarEvent)
            error = null
        } catch (e: SessionExpiredException) {
            state.onSessionExpired()
        } catch (e: Exception) {
            error = e.message
        } finally {
            loading = false
        }
    }

    LaunchedEffect(Unit) { load() }

    DetailHeader("Calendar", "Next 30 days")
    ContentSheet {
        RefreshRow("Upcoming school events", loading) { scope.launch { load() } }
        Spacer(Modifier.height(8.dp))
        when {
            loading && events == null -> LoadingCard("Loading calendar…")
            events == null -> ErrorCard(error ?: "Could not load the calendar.") { scope.launch { load() } }
            events!!.isEmpty() -> EmptyCard(
                Icons.Outlined.CalendarMonth, "No upcoming events",
                "Nothing is scheduled for you in the next 30 days.",
            )
            else -> MsdCard {
                Column {
                    events!!.forEach { event ->
                        MsdListRow(
                            title = event.title,
                            subtitle = listOfNotNull(
                                formatEventWhen(event),
                                event.location,
                                event.audienceLabel,
                            ).filter { it.isNotBlank() }.joinToString(" · "),
                            icon = Icons.AutoMirrored.Outlined.EventNote,
                            pill = event.category.replaceFirstChar { it.uppercase() } to PillTone.Info,
                        )
                    }
                }
            }
        }
    }
}

// ------------------------------------------------------- Attendance (view)

@Composable
fun AttendanceViewScreen(state: PortalState, onBack: () -> Unit) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    val role = state.activeRole
    val child = state.selectedChild
    var detail by remember { mutableStateOf<AttendanceDetail?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(true) }

    suspend fun load() {
        loading = true
        try {
            val path = when {
                role == "student" -> "/v1/attendance/me"
                role == "guardian" && child != null -> "/v1/attendance/students/${child.studentId}"
                else -> null
            }
            if (path == null) {
                error = "Attendance is not available for this role."
            } else {
                detail = parseAttendanceDetail(state.api.get(path))
                error = null
            }
        } catch (e: SessionExpiredException) {
            state.onSessionExpired()
        } catch (e: Exception) {
            error = e.message
        } finally {
            loading = false
        }
    }

    LaunchedEffect(role, child?.studentId) { load() }

    val who = detail?.displayName ?: child?.displayName ?: state.user?.displayName ?: ""
    DetailHeader("Attendance", who, onBack = onBack)
    ContentSheet {
        RefreshRow("Submitted school days only", loading) { scope.launch { load() } }
        Spacer(Modifier.height(8.dp))
        when {
            loading && detail == null -> LoadingCard("Loading attendance…")
            detail == null -> ErrorCard(error ?: "Attendance is unavailable.") { scope.launch { load() } }
            else -> {
                val d = detail!!
                val summary = d.summary
                MsdCard {
                    if (summary?.percentage != null) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            MsdAttendanceRing(summary.percentage.toInt())
                            Spacer(Modifier.width(16.dp))
                            Column {
                                Text(
                                    "${d.displayName} · ${listOfNotNull(d.grade, d.section).joinToString("-")}",
                                    style = MaterialTheme.typography.titleSmall, color = colors.textPrimary,
                                )
                                Spacer(Modifier.height(6.dp))
                                Text("Present: ${summary.present} days", style = MaterialTheme.typography.bodyMedium, color = colors.successText)
                                Text("Late: ${summary.late} days", style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary)
                                Text("Absent: ${summary.absent} days", style = MaterialTheme.typography.bodyMedium, color = colors.error)
                                Text("Leave: ${summary.leave} days", style = MaterialTheme.typography.bodyMedium, color = colors.warningText)
                                Text(
                                    "Out of ${summary.total} submitted school days.",
                                    style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                                )
                            }
                        }
                    } else {
                        Column {
                            Text(
                                "No attendance data yet",
                                style = MaterialTheme.typography.titleSmall, color = colors.textPrimary,
                            )
                            Spacer(Modifier.height(6.dp))
                            Text(
                                "No submitted attendance days are recorded yet, so there is no percentage to show.",
                                style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                            )
                        }
                    }
                }
                Spacer(Modifier.height(12.dp))
                MsdCard {
                    Column {
                        MsdSectionTitle("Recent days")
                        if (d.records.isEmpty()) {
                            Text(
                                "No submitted days yet.",
                                style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                            )
                        } else {
                            d.records.take(30).forEach { record ->
                                MsdListRow(
                                    title = formatDate(record.date),
                                    subtitle = record.note,
                                    icon = Icons.Outlined.CheckCircle,
                                    pill = attendanceStatusLabel(record.status) to when (record.status) {
                                        "present" -> PillTone.Success
                                        "absent" -> PillTone.Error
                                        "late" -> PillTone.Warning
                                        "leave" -> PillTone.Info
                                        else -> PillTone.Neutral
                                    },
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}

// ------------------------------------------------- Teacher: classes/register

@Composable
fun TeacherClassesScreen(state: PortalState, onOpenRegister: (AssignedSection) -> Unit) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    val dashboard = state.dashboard
    val today = dashboard?.date ?: LocalDate.now().toString()

    DetailHeader("My classes", "Attendance for ${formatDate(today)}")
    ContentSheet {
        RefreshRow("Assigned sections", state.loadingDashboard) {
            scope.launch { state.loadDashboard() }
        }
        Spacer(Modifier.height(8.dp))
        if (state.dashboardCachedAt != null) {
            OfflineBanner(state.dashboardCachedAt!!, state.dashboardError) {
                scope.launch { state.loadDashboard() }
            }
            Spacer(Modifier.height(12.dp))
        }
        when {
            dashboard == null && state.loadingDashboard -> LoadingCard("Loading your classes…")
            dashboard == null -> ErrorCard(state.dashboardError ?: "Could not load your classes.") {
                scope.launch { state.loadDashboard() }
            }
            dashboard.assignedSections.isEmpty() -> EmptyCard(
                Icons.Outlined.Groups, "No assigned classes",
                "The school office has not assigned you a section yet.",
            )
            else -> {
                dashboard.assignedSections.forEach { section ->
                    val day = section.attendanceToday
                    MsdCard(onClick = { onOpenRegister(section) }) {
                        Column {
                            MsdListRow(
                                title = "${section.classLabel} · ${section.subjects.joinToString(", ").ifBlank { "Assigned" }}",
                                subtitle = listOfNotNull(
                                    section.studentCount?.let { "$it students" },
                                    if (section.isClassTeacher) "Class teacher" else null,
                                    day?.let { "${it.marked}/${it.total} marked" },
                                ).joinToString(" · "),
                                icon = Icons.Outlined.Groups,
                                pill = attendanceStatusLabel(day?.status ?: "not_started") to when (day?.status) {
                                    "submitted", "locked" -> PillTone.Success
                                    "draft" -> PillTone.Warning
                                    else -> PillTone.Error
                                },
                                showChevron = true,
                            )
                            Text(
                                when (day?.status) {
                                    "submitted" -> "Attendance submitted for today. Tap to view."
                                    "locked" -> "Attendance locked for today. Tap to view."
                                    "draft" -> "Register started but not submitted. Tap to continue."
                                    else -> "Attendance not taken yet today. Tap to take it."
                                },
                                style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
                            )
                        }
                    }
                    Spacer(Modifier.height(12.dp))
                }
            }
        }
    }
}

@Composable
fun RegisterScreen(
    state: PortalState,
    sectionId: String,
    classLabel: String,
    initialDate: String,
    onBack: () -> Unit,
) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    var date by remember { mutableStateOf(initialDate) }
    var session by remember { mutableStateOf<RegisterSession?>(null) }
    var noRegister by remember { mutableStateOf(false) }
    var marks by remember { mutableStateOf<Map<String, String?>>(emptyMap()) }
    var loading by remember { mutableStateOf(true) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var notice by remember { mutableStateOf<String?>(null) }
    var unmarkedIds by remember { mutableStateOf<Set<String>>(emptySet()) }
    var dirty by remember { mutableStateOf(false) }
    var pendingDate by remember { mutableStateOf<String?>(null) }

    fun applySession(s: RegisterSession) {
        session = s
        noRegister = false
        marks = s.roster.associate { it.studentId to it.status }
        dirty = false
        unmarkedIds = emptySet()
    }

    suspend fun load(forDate: String) {
        loading = true
        error = null
        notice = null
        try {
            val query = ApiClient.query(mapOf("section_id" to sectionId, "date" to forDate))
            val list = state.api.get("/v1/attendance/sessions$query")
            val first = list.arr("sessions").firstOrNull()?.asObj()
            if (first == null) {
                session = null
                noRegister = true
                marks = emptyMap()
                dirty = false
            } else {
                val detail = state.api.get("/v1/attendance/sessions/${first.strOr("id")}")
                applySession(parseRegisterSession(detail))
            }
        } catch (e: SessionExpiredException) {
            state.onSessionExpired()
        } catch (e: Exception) {
            error = e.message
        } finally {
            loading = false
        }
    }

    LaunchedEffect(date) { load(date) }

    fun marksPayload(): List<Map<String, Any?>> =
        marks.entries.filter { it.value != null }.map {
            mapOf("student_id" to it.key, "status" to it.value)
        }

    suspend fun saveDraft(): Boolean {
        val s = session ?: return false
        val updated = state.api.post(
            "/v1/attendance/sessions/${s.id}/save-draft",
            mapOf("marks" to marksPayload()),
        )
        applySession(parseRegisterSession(updated))
        return true
    }

    val roster = session?.roster ?: emptyList()
    val counts = listOf("present", "absent", "late", "leave").associateWith { status ->
        marks.values.count { it == status }
    }
    val unmarkedCount = roster.count { marks[it.studentId] == null }
    val editable = session?.isEditable == true

    DetailHeader("Attendance · $classLabel", formatDate(date), onBack = onBack)
    ContentSheet {
        // Date picker: previous / today / next (48dp targets).
        Row(
            Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(Modifier.weight(1f)) {
                MsdSecondaryButton("‹ Previous day", onClick = {
                    val target = LocalDate.parse(date).minusDays(1).toString()
                    if (dirty) pendingDate = target else date = target
                })
            }
            Box(Modifier.weight(1f)) {
                MsdSecondaryButton("Today", onClick = {
                    val target = LocalDate.now().toString()
                    if (dirty && target != date) pendingDate = target else date = target
                })
            }
            Box(Modifier.weight(1f)) {
                MsdSecondaryButton("Next day ›", onClick = {
                    val target = LocalDate.parse(date).plusDays(1).toString()
                    if (dirty) pendingDate = target else date = target
                })
            }
        }
        Spacer(Modifier.height(12.dp))

        when {
            loading -> LoadingCard("Loading register…")
            error != null && session == null && !noRegister -> ErrorCard(error!!) {
                scope.launch { load(date) }
            }
            noRegister -> {
                EmptyCard(
                    Icons.Outlined.Groups, "No register for ${formatDate(date)}",
                    "Attendance has not been started for $classLabel on this date.",
                )
                Spacer(Modifier.height(12.dp))
                MsdPrimaryButton(
                    text = if (busy) "Starting…" else "Start register",
                    enabled = !busy,
                    onClick = {
                        busy = true
                        error = null
                        scope.launch {
                            try {
                                val created = state.api.post(
                                    "/v1/attendance/sessions",
                                    mapOf("section_id" to sectionId, "date" to date),
                                )
                                applySession(parseRegisterSession(created))
                                notice = "Register started. Mark every student, then submit."
                            } catch (e: SessionExpiredException) {
                                state.onSessionExpired()
                            } catch (e: Exception) {
                                error = e.message
                            } finally {
                                busy = false
                            }
                        }
                    },
                )
                if (error != null) {
                    Spacer(Modifier.height(12.dp))
                    ErrorCard(error!!)
                }
            }
            session != null -> {
                val s = session!!
                MsdCard {
                    Column {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(
                                "Status: ${attendanceStatusLabel(s.status)}",
                                style = MaterialTheme.typography.titleSmall, color = colors.textPrimary,
                                modifier = Modifier.weight(1f),
                            )
                            MsdStatusPill(
                                attendanceStatusLabel(s.status),
                                when (s.status) {
                                    "submitted", "locked" -> PillTone.Success
                                    else -> PillTone.Warning
                                },
                            )
                        }
                        Spacer(Modifier.height(6.dp))
                        Text(
                            "Present ${counts["present"]} · Absent ${counts["absent"]} · " +
                                "Late ${counts["late"]} · Leave ${counts["leave"]} · Unmarked $unmarkedCount",
                            style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                        )
                        if (!editable) {
                            Spacer(Modifier.height(6.dp))
                            Text(
                                if (s.status == "locked") {
                                    "This register is locked by the school office and cannot be changed here."
                                } else {
                                    "Submitted${s.submittedAt?.let { " on ${formatDateTime(it)}" } ?: ""}. " +
                                        "Corrections are made by the school office."
                                },
                                style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                            )
                        } else if (dirty) {
                            Spacer(Modifier.height(6.dp))
                            Text(
                                "Unsaved changes — not submitted yet.",
                                style = MaterialTheme.typography.bodySmall, color = colors.warningText,
                            )
                        }
                    }
                }
                Spacer(Modifier.height(12.dp))

                if (notice != null) {
                    MsdCard {
                        Text(notice!!, style = MaterialTheme.typography.bodyMedium, color = colors.successText)
                    }
                    Spacer(Modifier.height(12.dp))
                }
                if (error != null) {
                    ErrorCard(error!!)
                    Spacer(Modifier.height(12.dp))
                }
                if (unmarkedIds.isNotEmpty()) {
                    val names = roster.filter { it.studentId in unmarkedIds }.joinToString(", ") { it.displayName }
                    MsdCard {
                        Column {
                            Text(
                                "Still unmarked — mark these students before submitting:",
                                style = MaterialTheme.typography.titleSmall, color = colors.error,
                            )
                            Spacer(Modifier.height(4.dp))
                            Text(names, style = MaterialTheme.typography.bodyMedium, color = colors.textPrimary)
                        }
                    }
                    Spacer(Modifier.height(12.dp))
                }

                if (editable) {
                    MsdSecondaryButton("Mark all present", onClick = {
                        marks = roster.associate { it.studentId to "present" }
                        dirty = true
                        unmarkedIds = emptySet()
                    })
                    Spacer(Modifier.height(12.dp))
                }

                roster.forEach { entry ->
                    val selected = marks[entry.studentId]
                    val highlighted = entry.studentId in unmarkedIds
                    MsdCard {
                        Column {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Column(Modifier.weight(1f)) {
                                    Text(
                                        entry.displayName,
                                        style = MaterialTheme.typography.titleSmall,
                                        color = if (highlighted) colors.error else colors.textPrimary,
                                    )
                                    Text(
                                        entry.admissionNo?.let { "Adm. $it" } ?: "",
                                        style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                                    )
                                }
                                if (!editable) {
                                    MsdStatusPill(
                                        attendanceStatusLabel(selected),
                                        when (selected) {
                                            "present" -> PillTone.Success
                                            "absent" -> PillTone.Error
                                            "late" -> PillTone.Warning
                                            "leave" -> PillTone.Info
                                            else -> PillTone.Neutral
                                        },
                                    )
                                }
                            }
                            if (editable) {
                                Spacer(Modifier.height(10.dp))
                                Row(
                                    Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                                ) {
                                    listOf(
                                        "present" to "P", "absent" to "A",
                                        "late" to "L", "leave" to "Leave",
                                    ).forEach { (status, label) ->
                                        val isSelected = selected == status
                                        Box(
                                            Modifier
                                                .weight(1f)
                                                .heightIn(min = 48.dp)
                                                .clip(RoundedCornerShape(MsdRadius.field))
                                                .background(
                                                    if (isSelected) colors.accentSurface else colors.surfaceSubtle,
                                                )
                                                .border(
                                                    if (isSelected) 2.dp else 1.dp,
                                                    if (isSelected) colors.primary else colors.outline,
                                                    RoundedCornerShape(MsdRadius.field),
                                                )
                                                .clickable {
                                                    marks = marks + (entry.studentId to status)
                                                    dirty = true
                                                    unmarkedIds = unmarkedIds - entry.studentId
                                                }
                                                .semantics {
                                                    contentDescription =
                                                        "Mark ${entry.displayName} ${attendanceStatusLabel(status)}"
                                                }
                                                .padding(vertical = 12.dp),
                                            contentAlignment = Alignment.Center,
                                        ) {
                                            Text(
                                                label,
                                                style = MaterialTheme.typography.labelLarge,
                                                color = if (isSelected) colors.accentText else colors.textSecondary,
                                                fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal,
                                            )
                                        }
                                    }
                                }
                            }
                        }
                    }
                    Spacer(Modifier.height(10.dp))
                }

                if (editable) {
                    Spacer(Modifier.height(4.dp))
                    Row(
                        Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        Box(Modifier.weight(1f)) {
                            MsdSecondaryButton(if (busy) "Saving…" else "Save draft", onClick = {
                                if (!busy) {
                                    busy = true
                                    error = null
                                    notice = null
                                    scope.launch {
                                        try {
                                            saveDraft()
                                            notice = "Draft saved on the server. Not submitted yet."
                                        } catch (e: SessionExpiredException) {
                                            state.onSessionExpired()
                                        } catch (e: Exception) {
                                            error = "Draft could not be saved: ${e.message} " +
                                                "Your marks are kept on this screen — not submitted."
                                        } finally {
                                            busy = false
                                        }
                                    }
                                }
                            })
                        }
                        Box(Modifier.weight(1f)) {
                            MsdPrimaryButton(
                                text = if (busy) "Submitting…" else "Submit attendance",
                                enabled = !busy,
                                onClick = {
                                    busy = true
                                    error = null
                                    notice = null
                                    scope.launch {
                                        try {
                                            // Persist marks first, then submit; success
                                            // is only claimed on the server's response.
                                            if (dirty) saveDraft()
                                            val submitted = state.api.post(
                                                "/v1/attendance/sessions/${s.id}/submit",
                                            )
                                            applySession(parseRegisterSession(submitted))
                                            notice = "Attendance submitted for $classLabel on ${formatDate(date)}."
                                            state.loadDashboard()
                                        } catch (e: SessionExpiredException) {
                                            state.onSessionExpired()
                                        } catch (e: ApiException) {
                                            if (e.unmarkedStudentIds.isNotEmpty()) {
                                                unmarkedIds = e.unmarkedStudentIds.toSet()
                                                error = "Not submitted: ${e.unmarkedStudentIds.size} " +
                                                    "student(s) are still unmarked."
                                            } else {
                                                error = "Not submitted: ${e.message} " +
                                                    "Your marks are kept on this screen — retry when ready."
                                            }
                                        } catch (e: Exception) {
                                            error = "Not submitted: ${e.message} " +
                                                "Your marks are kept on this screen — retry when ready."
                                        } finally {
                                            busy = false
                                        }
                                    }
                                },
                            )
                        }
                    }
                }
            }
        }
    }

    if (pendingDate != null) {
        AlertDialog(
            onDismissRequest = { pendingDate = null },
            title = { Text("Unsaved marks") },
            text = { Text("You have unsaved marks for ${formatDate(date)}. Changing the date will discard them. Save a draft first to keep them.") },
            confirmButton = {
                TextButton(onClick = {
                    date = pendingDate!!
                    pendingDate = null
                }) { Text("Discard and change date") }
            },
            dismissButton = {
                TextButton(onClick = { pendingDate = null }) { Text("Stay") }
            },
        )
    }
}

// ---------------------------------------------- Honest M4/M5 placeholders

@Composable
fun FeesScreen(state: PortalState, onBack: () -> Unit) {
    val colors = MsdThemeTokens.colors
    val who = state.selectedChild?.displayName ?: state.user?.displayName ?: ""
    DetailHeader("Fees", who, onBack = onBack)
    ContentSheet {
        MsdCard {
            Column {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Outlined.AccountBalanceWallet, contentDescription = null, tint = colors.accentText, modifier = Modifier.size(26.dp))
                    Spacer(Modifier.width(12.dp))
                    Text(
                        "Fees arrive in M5 — not enabled",
                        style = MaterialTheme.typography.titleMedium, color = colors.textPrimary,
                    )
                }
                Spacer(Modifier.height(10.dp))
                Text(
                    "Fee bills, balances and online payment are not part of this build, " +
                        "so no amounts are shown here. They switch on only after the school " +
                        "approves the fee structure and a payment gateway. Until then, please " +
                        "use the school office for fee queries.",
                    style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                )
                Spacer(Modifier.height(14.dp))
                MsdPrimaryButton(text = "Pay online — not enabled", onClick = {}, enabled = false)
                Spacer(Modifier.height(8.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Outlined.Lock, contentDescription = null, tint = colors.textMuted, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text(
                        "Student fee view will stay read-only; payment is for parents/guardians.",
                        style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                    )
                }
            }
        }
    }
}

@Composable
fun AcademicsScreen(state: PortalState, onBack: () -> Unit) {
    val colors = MsdThemeTokens.colors
    val who = state.selectedChild?.displayName ?: state.user?.displayName ?: ""
    DetailHeader("Academics", who, onBack = onBack)
    ContentSheet {
        MsdCard {
            Column {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.AutoMirrored.Outlined.MenuBook, contentDescription = null, tint = colors.accentText, modifier = Modifier.size(26.dp))
                    Spacer(Modifier.width(12.dp))
                    Text(
                        "Homework & results arrive in M4",
                        style = MaterialTheme.typography.titleMedium, color = colors.textPrimary,
                    )
                }
                Spacer(Modifier.height(10.dp))
                Text(
                    "Homework, assignments and published results are not part of this " +
                        "build yet, so nothing is shown here rather than placeholder marks. " +
                        "Attendance, timetable, notices and calendar are live in this build.",
                    style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                )
            }
        }
        Spacer(Modifier.height(12.dp))
        MsdCard {
            Column {
                MsdSectionTitle("Coming in M4")
                MsdListRow(
                    title = "Homework",
                    subtitle = "Set by teachers for your class",
                    icon = Icons.AutoMirrored.Outlined.Assignment,
                    pill = "M4" to PillTone.Accent,
                )
                MsdListRow(
                    title = "Results",
                    subtitle = "Only results published by the school",
                    icon = Icons.AutoMirrored.Outlined.MenuBook,
                    pill = "M4" to PillTone.Accent,
                )
            }
        }
    }
}

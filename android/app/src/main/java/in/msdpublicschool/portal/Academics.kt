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
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Assignment
import androidx.compose.material.icons.automirrored.outlined.MenuBook
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.Groups
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.School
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
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import `in`.msdpublicschool.portal.designsystem.MsdCard
import `in`.msdpublicschool.portal.designsystem.MsdChip
import `in`.msdpublicschool.portal.designsystem.MsdContextSelector
import `in`.msdpublicschool.portal.designsystem.MsdField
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

/**
 * M4 academics: homework + published results/report card (student, parent),
 * homework create/publish + completion roster and marks entry (teacher).
 * Every value comes from the API (docs/M4_API_CONTRACT.md); success is only
 * claimed on the server's response, failures are labelled "not submitted".
 */

// ------------------------------------------------------------- shared bits

private fun stateTone(state: String): PillTone = when (state) {
    "done", "published" -> PillTone.Success
    "done_late", "draft" -> PillTone.Warning
    "overdue" -> PillTone.Error
    "archived" -> PillTone.Neutral
    else -> PillTone.Info
}

@Composable
private fun ChipRow(options: List<Pair<String, String>>, selected: String, onSelect: (String) -> Unit) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        options.forEach { (key, label) ->
            MsdChip(label, selected == key, { onSelect(key) })
        }
    }
}

/** Load with offline cache fallback (stale banner), like M3 notices. */
private class CachedLoad<T>(
    val value: T?, val cachedAt: Long?, val error: String?,
)

private suspend fun <T> loadCached(
    state: PortalState,
    cacheKey: String,
    path: String,
    parse: (Map<String, Any?>) -> T,
): CachedLoad<T> {
    return try {
        val raw = state.api.requestRaw("GET", path)
        val parsed = parse(Json.parseObject(raw))
        state.store.cachePayload(state.cacheOwner, cacheKey, raw)
        CachedLoad(parsed, null, null)
    } catch (e: SessionExpiredException) {
        state.onSessionExpired()
        CachedLoad(null, null, e.message)
    } catch (e: Exception) {
        val cached = state.store.cachedPayload(state.cacheOwner, cacheKey)
        if (cached != null) {
            try {
                return CachedLoad(parse(Json.parseObject(cached.first)), cached.second, e.message)
            } catch (ignored: Exception) { /* fall through */ }
        }
        CachedLoad(null, null, e.message)
    }
}

// ------------------------------------------------- Student/parent homework

@Composable
fun HomeworkScreen(
    state: PortalState,
    onBack: () -> Unit,
    onSwitchChild: () -> Unit,
) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    val role = state.activeRole
    val child = state.selectedChild
    var filter by remember { mutableStateOf("all") }
    var items by remember { mutableStateOf<List<Homework>?>(null) }
    var cachedAt by remember { mutableStateOf<Long?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(true) }
    var openId by remember { mutableStateOf<String?>(null) }

    val who = if (role == "guardian") child?.displayName else state.user?.displayName
    val cacheKey = "homework_${if (role == "guardian") child?.studentId ?: "none" else "me"}"

    suspend fun load() {
        loading = true
        val path = when {
            role == "student" -> "/v1/homework/me"
            role == "guardian" && child != null -> "/v1/homework/students/${child.studentId}"
            else -> null
        }
        if (path == null) {
            error = "Homework is not available for this role."
            loading = false
            return
        }
        val result = loadCached(state, cacheKey, path) { obj ->
            obj.arr("homework").mapNotNull { it.asObj() }.map(::parseHomework)
        }
        items = result.value; cachedAt = result.cachedAt; error = result.error
        loading = false
    }

    LaunchedEffect(role, child?.studentId) { load() }

    val open = items?.firstOrNull { it.id == openId }
    if (open != null) {
        HomeworkDetailScreen(
            state = state, homework = open, canSubmit = role == "student",
            onBack = { openId = null },
            onChanged = { updated ->
                items = items?.map { if (it.id == updated.id) updated else it }
                scope.launch { state.loadDashboard() }
            },
        )
        return
    }

    DetailHeader("Homework", who, onBack = onBack)
    ContentSheet {
        if (role == "guardian" && child != null) {
            MsdContextSelector(
                label = "My children",
                title = child.displayName,
                subtitle = "${child.classLabel} · Adm. ${child.admissionNo ?: "—"}",
                onClick = onSwitchChild,
            )
            Spacer(Modifier.height(12.dp))
        }
        RefreshRow("Set by your teachers", loading) { scope.launch { load() } }
        Spacer(Modifier.height(8.dp))
        if (cachedAt != null) {
            OfflineBanner(cachedAt!!, error) { scope.launch { load() } }
            Spacer(Modifier.height(12.dp))
        }
        ChipRow(
            listOf("all" to "All", "pending" to "Pending", "overdue" to "Overdue", "done" to "Done"),
            filter,
        ) { filter = it }
        Spacer(Modifier.height(12.dp))
        val shown = items?.filter {
            when (filter) {
                "pending" -> it.displayState == "pending"
                "overdue" -> it.displayState == "overdue"
                "done" -> it.displayState.startsWith("done")
                else -> true
            }
        }
        when {
            loading && items == null -> LoadingCard("Loading homework…")
            items == null -> ErrorCard(error ?: "Could not load homework.") { scope.launch { load() } }
            shown.isNullOrEmpty() -> EmptyCard(
                Icons.AutoMirrored.Outlined.Assignment,
                if (filter == "all") "No homework" else "Nothing ${filter} here",
                if (filter == "all") "No homework has been set yet."
                else "No homework is currently $filter.",
            )
            else -> shown.forEach { hw ->
                HomeworkCard(hw) { openId = hw.id }
                Spacer(Modifier.height(10.dp))
            }
        }
        if (role == "guardian") {
            Spacer(Modifier.height(4.dp))
            Text(
                "Parents can view homework status; only the student can mark it done or submit work.",
                style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
            )
        }
    }
}

@Composable
private fun HomeworkCard(hw: Homework, onClick: () -> Unit) {
    val colors = MsdThemeTokens.colors
    MsdCard(onClick = onClick) {
        Column {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(
                    Icons.AutoMirrored.Outlined.Assignment, contentDescription = null,
                    tint = colors.accentText, modifier = Modifier.size(22.dp),
                )
                Spacer(Modifier.width(10.dp))
                Column(Modifier.weight(1f)) {
                    Text(hw.title, style = MaterialTheme.typography.titleSmall, color = colors.textPrimary)
                    Text(
                        listOfNotNull(
                            hw.subject, hw.classLabel,
                            hw.dueDate?.let { "Due ${formatDate(it)}" },
                            if (hw.submissionType == "text") "Text submission" else null,
                        ).joinToString(" · "),
                        style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
                    )
                }
                MsdStatusPill(homeworkStateLabel(hw.displayState), stateTone(hw.displayState))
                Text("›", style = MaterialTheme.typography.titleLarge, color = colors.textMuted)
            }
            if (!hw.description.isNullOrBlank()) {
                Spacer(Modifier.height(6.dp))
                Text(
                    hw.description, style = MaterialTheme.typography.bodyMedium,
                    color = colors.textSecondary, maxLines = 2,
                )
            }
        }
    }
}

@Composable
private fun HomeworkDetailScreen(
    state: PortalState,
    homework: Homework,
    canSubmit: Boolean,
    onBack: () -> Unit,
    onChanged: (Homework) -> Unit,
) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    var hw by remember(homework.id) { mutableStateOf(homework) }
    var text by remember(homework.id) { mutableStateOf(homework.studentStatus?.submissionText ?: "") }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var notice by remember { mutableStateOf<String?>(null) }

    fun act(action: suspend () -> Map<String, Any?>, success: String) {
        busy = true; error = null; notice = null
        scope.launch {
            try {
                val updated = parseHomework(action())
                hw = updated
                onChanged(updated)
                notice = success
            } catch (e: SessionExpiredException) {
                state.onSessionExpired()
            } catch (e: Exception) {
                error = "Not submitted: ${e.message} Nothing was changed on the server — retry when ready."
            } finally {
                busy = false
            }
        }
    }

    DetailHeader("Homework", hw.subject, onBack = onBack)
    ContentSheet {
        MsdCard {
            Column {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        hw.title, style = MaterialTheme.typography.titleMedium,
                        color = colors.textPrimary, modifier = Modifier.weight(1f),
                    )
                    MsdStatusPill(homeworkStateLabel(hw.displayState), stateTone(hw.displayState))
                }
                Spacer(Modifier.height(6.dp))
                Text(
                    listOfNotNull(
                        hw.subject, hw.classLabel, hw.teacher?.let { "Set by $it" },
                        hw.dueDate?.let { "Due ${formatDate(it)}" },
                    ).joinToString(" · "),
                    style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
                )
                if (!hw.description.isNullOrBlank()) {
                    Spacer(Modifier.height(10.dp))
                    Text(hw.description!!, style = MaterialTheme.typography.bodyLarge, color = colors.textPrimary)
                }
                Spacer(Modifier.height(10.dp))
                Text(
                    if (hw.submissionType == "text") "Submission: type your answer in the app."
                    else "Submission: complete it offline (notebook) and mark it done here.",
                    style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                )
                if (hw.attachmentsStatus == "disabled_no_storage") {
                    Spacer(Modifier.height(6.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Outlined.Lock, contentDescription = null, tint = colors.textMuted, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(8.dp))
                        Text(
                            "File attachments are not enabled yet — no upload is available.",
                            style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                        )
                    }
                }
                val st = hw.studentStatus
                if (st?.status == "done") {
                    Spacer(Modifier.height(10.dp))
                    Text(
                        "Done${st.doneAt?.let { " on ${formatDateTime(it)}" } ?: ""}" +
                            if (st.isLate) " (after the due date)" else "",
                        style = MaterialTheme.typography.bodyMedium, color = colors.successText,
                    )
                    if (!st.submissionText.isNullOrBlank()) {
                        Spacer(Modifier.height(6.dp))
                        Text(
                            "Submitted answer (version ${st.submissionVersion}" +
                                "${st.submittedAt?.let { ", ${formatDateTime(it)}" } ?: ""}):",
                            style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                        )
                        Text(st.submissionText, style = MaterialTheme.typography.bodyMedium, color = colors.textPrimary)
                    }
                }
            }
        }
        if (notice != null) {
            Spacer(Modifier.height(12.dp))
            MsdCard { Text(notice!!, style = MaterialTheme.typography.bodyMedium, color = colors.successText) }
        }
        if (error != null) {
            Spacer(Modifier.height(12.dp))
            ErrorCard(error!!)
        }
        Spacer(Modifier.height(14.dp))
        if (!canSubmit) {
            Text(
                "View only — only the student can mark this done or submit an answer.",
                style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
            )
        } else if (hw.submissionType == "text") {
            MsdField(
                label = "Your answer",
                value = text,
                onValueChange = { text = it },
                placeholder = "Type your answer here",
                singleLine = false,
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Default),
            )
            Spacer(Modifier.height(12.dp))
            MsdPrimaryButton(
                text = if (busy) "Submitting…" else "Submit answer",
                enabled = !busy && text.isNotBlank(),
                onClick = {
                    act(
                        { state.api.post("/v1/homework/${hw.id}/submit", mapOf("text" to text.trim())) },
                        "Answer submitted to the school server.",
                    )
                },
            )
            if (hw.studentStatus?.status == "done") {
                Spacer(Modifier.height(8.dp))
                Text(
                    "Submitting again replaces your answer and increases its version.",
                    style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                )
            }
        } else {
            if (hw.studentStatus?.status == "done") {
                MsdSecondaryButton(
                    text = if (busy) "Updating…" else "Mark as not done",
                    onClick = {
                        if (!busy) act(
                            { state.api.post("/v1/homework/${hw.id}/pending") },
                            "Marked as pending on the server.",
                        )
                    },
                )
            } else {
                MsdPrimaryButton(
                    text = if (busy) "Saving…" else "Mark as done",
                    enabled = !busy,
                    onClick = {
                        act(
                            { state.api.post("/v1/homework/${hw.id}/done") },
                            "Marked as done on the server.",
                        )
                    },
                )
            }
        }
    }
}

// ---------------------------------------------- Student/parent results

@Composable
fun ResultsScreen(
    state: PortalState,
    onBack: () -> Unit,
    onSwitchChild: () -> Unit,
) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    val role = state.activeRole
    val child = state.selectedChild
    var results by remember { mutableStateOf<List<ResultItem>?>(null) }
    var report by remember { mutableStateOf<ReportCard?>(null) }
    var cachedAt by remember { mutableStateOf<Long?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(true) }

    val who = if (role == "guardian") child?.displayName else state.user?.displayName
    val keySuffix = if (role == "guardian") child?.studentId ?: "none" else "me"

    suspend fun load() {
        loading = true
        val base = when {
            role == "student" -> "me"
            role == "guardian" && child != null -> "students/${child.studentId}"
            else -> null
        }
        if (base == null) {
            error = "Results are not available for this role."
            loading = false
            return
        }
        val r = loadCached(state, "results_$keySuffix", "/v1/results/$base") { obj ->
            obj.arr("results").mapNotNull { it.asObj() }.map(::parseResultItem)
        }
        val rc = loadCached(state, "report_$keySuffix", "/v1/report-cards/$base") { parseReportCard(it) }
        results = r.value; report = rc.value
        cachedAt = r.cachedAt ?: rc.cachedAt
        error = r.error ?: rc.error
        loading = false
    }

    LaunchedEffect(role, child?.studentId) { load() }

    DetailHeader("Results", who, onBack = onBack)
    ContentSheet {
        if (role == "guardian" && child != null) {
            MsdContextSelector(
                label = "My children",
                title = child.displayName,
                subtitle = "${child.classLabel} · Adm. ${child.admissionNo ?: "—"}",
                onClick = onSwitchChild,
            )
            Spacer(Modifier.height(12.dp))
        }
        RefreshRow("Published results only", loading) { scope.launch { load() } }
        Spacer(Modifier.height(8.dp))
        if (cachedAt != null) {
            OfflineBanner(cachedAt!!, error) { scope.launch { load() } }
            Spacer(Modifier.height(12.dp))
        }
        when {
            loading && results == null && report == null -> LoadingCard("Loading results…")
            results == null && report == null ->
                ErrorCard(error ?: "Could not load results.") { scope.launch { load() } }
            else -> {
                report?.let { ReportCardView(it) }
                Spacer(Modifier.height(12.dp))
                MsdCard {
                    Column {
                        MsdSectionTitle("Published assessments")
                        if (results.isNullOrEmpty()) {
                            Text(
                                "No results have been published yet. Marks appear here only " +
                                    "after the school approves and publishes them.",
                                style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                            )
                        } else {
                            results!!.forEach { item -> ResultRow(item) }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ResultRow(item: ResultItem) {
    val colors = MsdThemeTokens.colors
    val markText = when {
        item.absent -> "Absent"
        item.exempt -> "Exempt"
        else -> "${formatMarks(item.marksObtained)} / ${formatMarks(item.maxMarks)}" +
            (item.percentage?.let { " · ${formatPercent(it)}" } ?: "") +
            (item.grade?.let { " · Grade $it" } ?: "")
    }
    MsdListRow(
        title = "${item.subject ?: "Subject"} · ${item.title}",
        subtitle = listOfNotNull(
            item.assessmentType,
            item.assessmentDate?.let { formatDate(it) },
            if (item.publicationVersion > 1) "Corrected (v${item.publicationVersion})" else null,
        ).joinToString(" · "),
        icon = Icons.AutoMirrored.Outlined.MenuBook,
        pill = markText to when {
            item.absent -> PillTone.Error
            item.exempt -> PillTone.Neutral
            else -> PillTone.Success
        },
    )
}

@Composable
private fun ReportCardView(report: ReportCard) {
    val colors = MsdThemeTokens.colors
    MsdCard {
        Column {
            MsdSectionTitle("Report card${report.termName?.let { " · $it" } ?: ""}")
            Text(
                "${report.displayName} · ${listOfNotNull(report.grade, report.section).joinToString("-")}" +
                    (report.admissionNo?.let { " · Adm. $it" } ?: ""),
                style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
            )
            Spacer(Modifier.height(10.dp))
            if (report.subjects.isEmpty() || report.overallPercentage == null) {
                Text(
                    "No published results in this term yet, so there is no overall percentage to show.",
                    style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                )
            } else {
                report.subjects.forEach { subject ->
                    MsdListRow(
                        title = subject.subject ?: "Subject",
                        subtitle = listOfNotNull(
                            if (subject.percentage != null)
                                "${formatMarks(subject.marksObtained)} / ${formatMarks(subject.maxMarks)}"
                            else "No scored assessments",
                            if (subject.absentCount > 0) "${subject.absentCount} absent" else null,
                            if (subject.exemptCount > 0) "${subject.exemptCount} exempt" else null,
                        ).joinToString(" · "),
                        icon = Icons.Outlined.School,
                        pill = (subject.percentage?.let { formatPercent(it) } ?: "—") +
                            (subject.grade?.let { " · $it" } ?: "") to PillTone.Accent,
                    )
                }
                Spacer(Modifier.height(8.dp))
                Text(
                    "Total ${formatMarks(report.totalObtained)} / ${formatMarks(report.totalMax)} · " +
                        "Overall ${formatPercent(report.overallPercentage)}" +
                        (report.overallGrade?.let { " · Grade $it" } ?: ""),
                    style = MaterialTheme.typography.titleSmall, color = colors.textPrimary,
                    fontWeight = FontWeight.Bold,
                )
            }
            Spacer(Modifier.height(8.dp))
            Text(
                "Attendance in term: ${formatPercent(report.attendancePercentage)}" +
                    if (report.attendancePercentage == null) " (no submitted days in range)" else "",
                style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
            )
            Spacer(Modifier.height(4.dp))
            Text(
                "Class rank: not available — the school has not confirmed a rank policy, " +
                    "and no public class ranking is shown.",
                style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
            )
            if (report.gradeBandsAreDemo) {
                Spacer(Modifier.height(4.dp))
                Text(
                    report.gradeBandsNote
                        ?: "Grades use demo grade bands until the school confirms its scheme.",
                    style = MaterialTheme.typography.bodySmall, color = colors.warningText,
                )
            }
        }
    }
}

// ------------------------------------------------------------- Teacher hub

@Composable
fun TeacherAcademicsScreen(state: PortalState, onBack: () -> Unit) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    var tab by remember { mutableStateOf("homework") }
    var assignments by remember { mutableStateOf<List<TeacherAssignment>?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(true) }
    var openHomeworkId by remember { mutableStateOf<String?>(null) }
    var openAssessmentId by remember { mutableStateOf<String?>(null) }
    var creatingHomework by remember { mutableStateOf(false) }
    var creatingAssessment by remember { mutableStateOf(false) }

    suspend fun loadAssignments() {
        loading = true
        try {
            val obj = state.api.get("/v1/me/assignments")
            assignments = obj.arr("assignments").mapNotNull { it.asObj() }.map(::parseTeacherAssignment)
            error = null
        } catch (e: SessionExpiredException) {
            state.onSessionExpired()
        } catch (e: Exception) {
            error = e.message
        } finally {
            loading = false
        }
    }

    LaunchedEffect(Unit) { loadAssignments() }

    when {
        creatingHomework && assignments != null -> {
            HomeworkCreateScreen(state, assignments!!, onBack = { creatingHomework = false }) { created ->
                creatingHomework = false
                openHomeworkId = created.id
                scope.launch { state.loadDashboard() }
            }
            return
        }
        openHomeworkId != null -> {
            TeacherHomeworkDetailScreen(state, openHomeworkId!!, onBack = { openHomeworkId = null })
            return
        }
        creatingAssessment && assignments != null -> {
            AssessmentCreateScreen(state, assignments!!, onBack = { creatingAssessment = false }) { created ->
                creatingAssessment = false
                openAssessmentId = created.id
                scope.launch { state.loadDashboard() }
            }
            return
        }
        openAssessmentId != null -> {
            MarksEntryScreen(state, openAssessmentId!!, onBack = { openAssessmentId = null })
            return
        }
    }

    DetailHeader("Homework & marks", "Your assigned sections and subjects", onBack = onBack)
    ContentSheet {
        ChipRow(listOf("homework" to "Homework", "marks" to "Marks"), tab) { tab = it }
        Spacer(Modifier.height(12.dp))
        when {
            loading && assignments == null -> LoadingCard("Loading your assignments…")
            assignments == null -> ErrorCard(error ?: "Could not load your assignments.") {
                scope.launch { loadAssignments() }
            }
            assignments!!.isEmpty() -> EmptyCard(
                Icons.Outlined.Groups, "No assigned classes",
                "The school office has not assigned you a section and subject yet.",
            )
            tab == "homework" -> TeacherHomeworkList(
                state = state,
                onOpen = { openHomeworkId = it },
                onCreate = { creatingHomework = true },
            )
            else -> TeacherAssessmentList(
                state = state,
                onOpen = { openAssessmentId = it },
                onCreate = { creatingAssessment = true },
            )
        }
        Spacer(Modifier.height(8.dp))
        Text(
            "You can set homework and enter marks only for your assigned section + subject. " +
                "Result approval and publication are done by the school office (admin).",
            style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
        )
    }
}

@Composable
private fun TeacherHomeworkList(state: PortalState, onOpen: (String) -> Unit, onCreate: () -> Unit) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    var filter by remember { mutableStateOf("all") }
    var items by remember { mutableStateOf<List<Homework>?>(null) }
    var cachedAt by remember { mutableStateOf<Long?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(true) }

    suspend fun load() {
        loading = true
        val result = loadCached(state, "teacher_homework", "/v1/homework") { obj ->
            obj.arr("homework").mapNotNull { it.asObj() }.map(::parseHomework)
        }
        items = result.value; cachedAt = result.cachedAt; error = result.error
        loading = false
    }
    LaunchedEffect(Unit) { load() }

    RefreshRow("Homework for your classes", loading) { scope.launch { load() } }
    Spacer(Modifier.height(8.dp))
    if (cachedAt != null) {
        OfflineBanner(cachedAt!!, error) { scope.launch { load() } }
        Spacer(Modifier.height(12.dp))
    }
    MsdPrimaryButton("Set new homework", onClick = onCreate)
    Spacer(Modifier.height(12.dp))
    ChipRow(
        listOf("all" to "All", "published" to "Published", "draft" to "Drafts", "archived" to "Archived"),
        filter,
    ) { filter = it }
    Spacer(Modifier.height(12.dp))
    val shown = items?.filter { filter == "all" || it.status == filter }
    when {
        loading && items == null -> LoadingCard("Loading homework…")
        items == null -> ErrorCard(error ?: "Could not load homework.") { scope.launch { load() } }
        shown.isNullOrEmpty() -> EmptyCard(
            Icons.AutoMirrored.Outlined.Assignment, "No homework here",
            "Homework you set for your classes will appear here.",
        )
        else -> shown.forEach { hw ->
            MsdCard(onClick = { onOpen(hw.id) }) {
                Column {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text(hw.title, style = MaterialTheme.typography.titleSmall, color = colors.textPrimary)
                            Text(
                                listOfNotNull(
                                    hw.subject, hw.classLabel,
                                    hw.dueDate?.let { "Due ${formatDate(it)}" },
                                    hw.completionTotal?.let { "${hw.completionDone ?: 0}/$it done" },
                                    hw.completionOverdue?.takeIf { it > 0 }?.let { "$it overdue" },
                                ).joinToString(" · "),
                                style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
                            )
                        }
                        MsdStatusPill(homeworkStateLabel(hw.status), stateTone(hw.status))
                        Text("›", style = MaterialTheme.typography.titleLarge, color = colors.textMuted)
                    }
                }
            }
            Spacer(Modifier.height(10.dp))
        }
    }
}

@Composable
private fun AssignmentPicker(
    assignments: List<TeacherAssignment>,
    selected: TeacherAssignment?,
    onSelect: (TeacherAssignment) -> Unit,
) {
    val colors = MsdThemeTokens.colors
    Text("Class and subject", style = MaterialTheme.typography.labelLarge, color = colors.textPrimary)
    Spacer(Modifier.height(8.dp))
    assignments.forEach { assignment ->
        val isSelected = selected?.sectionId == assignment.sectionId &&
            selected.subjectId == assignment.subjectId
        Box(
            Modifier.fillMaxWidth().heightIn(min = 52.dp)
                .clip(RoundedCornerShape(MsdRadius.field))
                .background(if (isSelected) colors.accentSurface else colors.surface)
                .border(
                    if (isSelected) 2.dp else 1.dp,
                    if (isSelected) colors.primary else colors.outline,
                    RoundedCornerShape(MsdRadius.field),
                )
                .clickable { onSelect(assignment) }
                .semantics { contentDescription = "Select ${assignment.label}" }
                .padding(horizontal = 14.dp, vertical = 12.dp),
            contentAlignment = Alignment.CenterStart,
        ) {
            Text(
                assignment.label + if (assignment.isClassTeacher) " · Class teacher" else "",
                style = MaterialTheme.typography.bodyLarge,
                color = if (isSelected) colors.accentText else colors.textPrimary,
                fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal,
            )
        }
        Spacer(Modifier.height(8.dp))
    }
}

@Composable
private fun HomeworkCreateScreen(
    state: PortalState,
    assignments: List<TeacherAssignment>,
    onBack: () -> Unit,
    onCreated: (Homework) -> Unit,
) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    var assignment by remember { mutableStateOf(assignments.firstOrNull()) }
    var title by remember { mutableStateOf("") }
    var description by remember { mutableStateOf("") }
    var dueDate by remember { mutableStateOf(LocalDate.now().plusDays(1).toString()) }
    var submissionType by remember { mutableStateOf("offline") }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    fun create(publish: Boolean) {
        val a = assignment ?: return
        val parsedDate = try { LocalDate.parse(dueDate.trim()) } catch (e: Exception) { null }
        if (title.isBlank()) { error = "Give the homework a title."; return }
        if (parsedDate == null) { error = "Due date must be YYYY-MM-DD, for example 2026-12-24."; return }
        busy = true; error = null
        scope.launch {
            try {
                val created = state.api.post(
                    "/v1/homework",
                    mapOf(
                        "section_id" to a.sectionId, "subject_id" to a.subjectId,
                        "title" to title.trim(),
                        "description" to description.trim().ifBlank { null },
                        "due_date" to parsedDate.toString(),
                        "submission_type" to submissionType,
                        "publish" to publish,
                    ),
                )
                onCreated(parseHomework(created))
            } catch (e: SessionExpiredException) {
                state.onSessionExpired()
            } catch (e: Exception) {
                error = "Not saved: ${e.message} Nothing was created on the server — retry when ready."
            } finally {
                busy = false
            }
        }
    }

    DetailHeader("Set homework", "For your assigned class and subject", onBack = onBack)
    ContentSheet {
        MsdCard {
            Column {
                AssignmentPicker(assignments, assignment) { assignment = it }
                Spacer(Modifier.height(8.dp))
                MsdField("Title", title, { title = it }, placeholder = "e.g. Exercise 4.2, questions 1–10")
                Spacer(Modifier.height(14.dp))
                MsdField(
                    "Instructions (optional)", description, { description = it },
                    placeholder = "What should students do?", singleLine = false,
                )
                Spacer(Modifier.height(14.dp))
                MsdField(
                    "Due date (YYYY-MM-DD)", dueDate, { dueDate = it },
                    placeholder = "2026-12-24",
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number, imeAction = ImeAction.Done),
                )
                Spacer(Modifier.height(14.dp))
                Text("Submission type", style = MaterialTheme.typography.labelLarge, color = colors.textPrimary)
                Spacer(Modifier.height(8.dp))
                ChipRow(
                    listOf("offline" to "Offline (notebook)", "text" to "Text in app"),
                    submissionType,
                ) { submissionType = it }
                Spacer(Modifier.height(8.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Outlined.Lock, contentDescription = null, tint = colors.textMuted, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text(
                        "File/photo attachments are not enabled yet (no file storage).",
                        style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                    )
                }
            }
        }
        if (error != null) {
            Spacer(Modifier.height(12.dp))
            ErrorCard(error!!)
        }
        Spacer(Modifier.height(14.dp))
        MsdPrimaryButton(
            text = if (busy) "Publishing…" else "Publish homework",
            enabled = !busy && assignment != null,
            onClick = { create(publish = true) },
        )
        Spacer(Modifier.height(10.dp))
        MsdSecondaryButton(
            text = if (busy) "Saving…" else "Save as draft",
            onClick = { if (!busy) create(publish = false) },
        )
        Spacer(Modifier.height(8.dp))
        Text(
            "Publishing notifies the class students and their linked parents in the app inbox " +
                "(push is not enabled). Drafts are visible only to you and the school office.",
            style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
        )
    }
}

@Composable
private fun TeacherHomeworkDetailScreen(state: PortalState, homeworkId: String, onBack: () -> Unit) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    var hw by remember { mutableStateOf<Homework?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var notice by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(true) }
    var busy by remember { mutableStateOf(false) }
    var confirmArchive by remember { mutableStateOf(false) }

    suspend fun load() {
        loading = true
        try {
            hw = parseHomework(state.api.get("/v1/homework/$homeworkId"))
            error = null
        } catch (e: SessionExpiredException) {
            state.onSessionExpired()
        } catch (e: Exception) {
            error = e.message
        } finally {
            loading = false
        }
    }
    LaunchedEffect(homeworkId) { load() }

    fun act(path: String, success: String) {
        busy = true; error = null; notice = null
        scope.launch {
            try {
                hw = parseHomework(state.api.post(path))
                notice = success
                state.loadDashboard()
            } catch (e: SessionExpiredException) {
                state.onSessionExpired()
            } catch (e: Exception) {
                error = "Not done: ${e.message} Nothing was changed on the server — retry when ready."
            } finally {
                busy = false
            }
        }
    }

    DetailHeader("Homework", hw?.let { "${it.subject ?: ""} · ${it.classLabel}" }, onBack = onBack)
    ContentSheet {
        RefreshRow("Completion from the server", loading) { scope.launch { load() } }
        Spacer(Modifier.height(8.dp))
        when {
            loading && hw == null -> LoadingCard("Loading homework…")
            hw == null -> ErrorCard(error ?: "Could not load this homework.") { scope.launch { load() } }
            else -> {
                val h = hw!!
                MsdCard {
                    Column {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(
                                h.title, style = MaterialTheme.typography.titleMedium,
                                color = colors.textPrimary, modifier = Modifier.weight(1f),
                            )
                            MsdStatusPill(homeworkStateLabel(h.status), stateTone(h.status))
                        }
                        Spacer(Modifier.height(6.dp))
                        Text(
                            listOfNotNull(
                                h.subject, h.classLabel,
                                h.dueDate?.let { "Due ${formatDate(it)}" },
                                if (h.submissionType == "text") "Text submission" else "Offline submission",
                            ).joinToString(" · "),
                            style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
                        )
                        if (!h.description.isNullOrBlank()) {
                            Spacer(Modifier.height(10.dp))
                            Text(h.description, style = MaterialTheme.typography.bodyLarge, color = colors.textPrimary)
                        }
                        Spacer(Modifier.height(10.dp))
                        Text(
                            "Done ${h.completionDone ?: 0} · Pending ${h.completionPending ?: 0} · " +
                                "Overdue ${h.completionOverdue ?: 0} of ${h.completionTotal ?: 0} students",
                            style = MaterialTheme.typography.bodyMedium, color = colors.textPrimary,
                        )
                    }
                }
                if (notice != null) {
                    Spacer(Modifier.height(12.dp))
                    MsdCard { Text(notice!!, style = MaterialTheme.typography.bodyMedium, color = colors.successText) }
                }
                if (error != null) {
                    Spacer(Modifier.height(12.dp))
                    ErrorCard(error!!)
                }
                Spacer(Modifier.height(14.dp))
                when (h.status) {
                    "draft" -> MsdPrimaryButton(
                        text = if (busy) "Publishing…" else "Publish homework",
                        enabled = !busy,
                        onClick = { act("/v1/homework/${h.id}/publish", "Homework published; the class has been notified in-app.") },
                    )
                    "published" -> MsdSecondaryButton(
                        text = if (busy) "Archiving…" else "Archive homework",
                        onClick = { if (!busy) confirmArchive = true },
                    )
                    else -> Text(
                        "Archived homework no longer appears in student lists.",
                        style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                    )
                }
                Spacer(Modifier.height(16.dp))
                MsdCard {
                    Column {
                        MsdSectionTitle("Students")
                        if (h.students.isEmpty()) {
                            Text(
                                "No enrolled students in this section.",
                                style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                            )
                        } else {
                            h.students.forEach { entry ->
                                val st = entry.status
                                val label = when {
                                    st.status == "done" && st.isLate -> "Done (late)"
                                    st.status == "done" -> "Done"
                                    st.isOverdue -> "Overdue"
                                    else -> "Pending"
                                }
                                Column {
                                    MsdListRow(
                                        title = entry.displayName,
                                        subtitle = listOfNotNull(
                                            entry.admissionNo?.let { "Adm. $it" },
                                            st.submittedAt?.let { "Submitted ${formatDateTime(it)}" },
                                            st.doneAt?.let { "Done ${formatDateTime(it)}" },
                                        ).joinToString(" · ").ifBlank { null },
                                        icon = Icons.Outlined.School,
                                        pill = label to stateTone(
                                            when {
                                                st.status == "done" && st.isLate -> "done_late"
                                                st.status == "done" -> "done"
                                                st.isOverdue -> "overdue"
                                                else -> "pending"
                                            },
                                        ),
                                    )
                                    if (!st.submissionText.isNullOrBlank()) {
                                        Text(
                                            "Answer (v${st.submissionVersion}): ${st.submissionText}",
                                            style = MaterialTheme.typography.bodyMedium,
                                            color = colors.textPrimary,
                                            modifier = Modifier.padding(start = 52.dp, bottom = 8.dp),
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
                Spacer(Modifier.height(8.dp))
                Text(
                    "Teacher feedback on submissions is not part of this build yet.",
                    style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                )
            }
        }
    }
    if (confirmArchive) {
        AlertDialog(
            onDismissRequest = { confirmArchive = false },
            title = { Text("Archive this homework?") },
            text = { Text("It will leave student lists. Completion records are kept.") },
            confirmButton = {
                TextButton(onClick = {
                    confirmArchive = false
                    act("/v1/homework/$homeworkId/archive", "Homework archived.")
                }) { Text("Archive") }
            },
            dismissButton = { TextButton(onClick = { confirmArchive = false }) { Text("Cancel") } },
        )
    }
}

// ------------------------------------------------------- Teacher: marks

@Composable
private fun TeacherAssessmentList(state: PortalState, onOpen: (String) -> Unit, onCreate: () -> Unit) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    var filter by remember { mutableStateOf("all") }
    var items by remember { mutableStateOf<List<Assessment>?>(null) }
    var cachedAt by remember { mutableStateOf<Long?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(true) }

    suspend fun load() {
        loading = true
        val result = loadCached(state, "teacher_assessments", "/v1/assessments") { obj ->
            obj.arr("assessments").mapNotNull { it.asObj() }.map(::parseAssessment)
        }
        items = result.value; cachedAt = result.cachedAt; error = result.error
        loading = false
    }
    LaunchedEffect(Unit) { load() }

    RefreshRow("Assessments for your classes", loading) { scope.launch { load() } }
    Spacer(Modifier.height(8.dp))
    if (cachedAt != null) {
        OfflineBanner(cachedAt!!, error) { scope.launch { load() } }
        Spacer(Modifier.height(12.dp))
    }
    MsdPrimaryButton("Create assessment", onClick = onCreate)
    Spacer(Modifier.height(12.dp))
    ChipRow(
        listOf(
            "all" to "All", "draft" to "Drafts", "submitted" to "In review",
            "approved" to "Approved", "published" to "Published",
        ),
        filter,
    ) { filter = it }
    Spacer(Modifier.height(12.dp))
    val shown = items?.filter { filter == "all" || it.status == filter }
    when {
        loading && items == null -> LoadingCard("Loading assessments…")
        items == null -> ErrorCard(error ?: "Could not load assessments.") { scope.launch { load() } }
        shown.isNullOrEmpty() -> EmptyCard(
            Icons.AutoMirrored.Outlined.MenuBook, "No assessments here",
            "Assessments you create for your classes will appear here.",
        )
        else -> shown.forEach { a ->
            MsdCard(onClick = { onOpen(a.id) }) {
                Column {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text(a.title, style = MaterialTheme.typography.titleSmall, color = colors.textPrimary)
                            Text(
                                listOfNotNull(
                                    a.subject, a.classLabel, a.assessmentType,
                                    "Max ${formatMarks(a.maxMarks)}",
                                    a.termName,
                                    a.assessmentDate?.let { formatDate(it) },
                                ).joinToString(" · "),
                                style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
                            )
                        }
                        MsdStatusPill(
                            assessmentStatusLabel(a.status),
                            when (a.status) {
                                "published" -> PillTone.Success
                                "draft" -> PillTone.Warning
                                "submitted", "approved" -> PillTone.Info
                                else -> PillTone.Neutral
                            },
                        )
                        Text("›", style = MaterialTheme.typography.titleLarge, color = colors.textMuted)
                    }
                    if (!a.returnRemarks.isNullOrBlank()) {
                        Spacer(Modifier.height(6.dp))
                        Text(
                            "Returned by office: ${a.returnRemarks}",
                            style = MaterialTheme.typography.bodySmall, color = colors.warningText,
                        )
                    }
                }
            }
            Spacer(Modifier.height(10.dp))
        }
    }
}

@Composable
private fun AssessmentCreateScreen(
    state: PortalState,
    assignments: List<TeacherAssignment>,
    onBack: () -> Unit,
    onCreated: (Assessment) -> Unit,
) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    var assignment by remember { mutableStateOf(assignments.firstOrNull()) }
    var types by remember { mutableStateOf<List<AssessmentType>?>(null) }
    var type by remember { mutableStateOf<AssessmentType?>(null) }
    var title by remember { mutableStateOf("") }
    var maxMarks by remember { mutableStateOf("25") }
    var date by remember { mutableStateOf(LocalDate.now().toString()) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(Unit) {
        try {
            val obj = state.api.get("/v1/assessment-types")
            val list = obj.arr("assessment_types").mapNotNull { it.asObj() }.map(::parseAssessmentType)
            types = list
            type = list.firstOrNull()
        } catch (e: SessionExpiredException) {
            state.onSessionExpired()
        } catch (e: Exception) {
            error = e.message
            types = emptyList()
        }
    }

    fun create() {
        val a = assignment ?: return
        val t = type
        val max = maxMarks.trim().toDoubleOrNull()
        val parsedDate = try { LocalDate.parse(date.trim()) } catch (e: Exception) { null }
        when {
            title.isBlank() -> { error = "Give the assessment a title."; return }
            t == null -> { error = "Choose an assessment type."; return }
            max == null || max <= 0 -> { error = "Maximum marks must be a positive number."; return }
            parsedDate == null -> { error = "Date must be YYYY-MM-DD."; return }
        }
        busy = true; error = null
        scope.launch {
            try {
                val created = state.api.post(
                    "/v1/assessments",
                    mapOf(
                        "section_id" to a.sectionId, "subject_id" to a.subjectId,
                        "assessment_type_id" to t!!.id, "title" to title.trim(),
                        "max_marks" to max, "assessment_date" to parsedDate.toString(),
                    ),
                )
                onCreated(parseAssessment(created))
            } catch (e: SessionExpiredException) {
                state.onSessionExpired()
            } catch (e: Exception) {
                error = "Not saved: ${e.message} Nothing was created on the server — retry when ready."
            } finally {
                busy = false
            }
        }
    }

    DetailHeader("Create assessment", "Draft marks entry opens next", onBack = onBack)
    ContentSheet {
        MsdCard {
            Column {
                AssignmentPicker(assignments, assignment) { assignment = it }
                Spacer(Modifier.height(8.dp))
                MsdField("Title", title, { title = it }, placeholder = "e.g. Unit Test 3 — Fractions")
                Spacer(Modifier.height(14.dp))
                Text("Assessment type", style = MaterialTheme.typography.labelLarge, color = colors.textPrimary)
                Spacer(Modifier.height(8.dp))
                when {
                    types == null -> Text(
                        "Loading assessment types…",
                        style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                    )
                    types!!.isEmpty() -> Text(
                        "No assessment types are configured. Ask the school office to add one.",
                        style = MaterialTheme.typography.bodyMedium, color = colors.warningText,
                    )
                    else -> types!!.forEach { option ->
                        val isSelected = type?.id == option.id
                        Box(
                            Modifier.fillMaxWidth().heightIn(min = 52.dp)
                                .clip(RoundedCornerShape(MsdRadius.field))
                                .background(if (isSelected) colors.accentSurface else colors.surface)
                                .border(
                                    if (isSelected) 2.dp else 1.dp,
                                    if (isSelected) colors.primary else colors.outline,
                                    RoundedCornerShape(MsdRadius.field),
                                )
                                .clickable { type = option }
                                .semantics { contentDescription = "Select ${option.name}" }
                                .padding(horizontal = 14.dp, vertical = 12.dp),
                            contentAlignment = Alignment.CenterStart,
                        ) {
                            Text(
                                option.name + if (option.isDemo) " (demo type)" else "",
                                style = MaterialTheme.typography.bodyLarge,
                                color = if (isSelected) colors.accentText else colors.textPrimary,
                                fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal,
                            )
                        }
                        Spacer(Modifier.height(8.dp))
                    }
                }
                Spacer(Modifier.height(6.dp))
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Box(Modifier.weight(1f)) {
                        MsdField(
                            "Maximum marks", maxMarks, { maxMarks = it }, placeholder = "25",
                            keyboardOptions = KeyboardOptions(
                                keyboardType = KeyboardType.Decimal, imeAction = ImeAction.Next,
                            ),
                        )
                    }
                    Box(Modifier.weight(1f)) {
                        MsdField(
                            "Date (YYYY-MM-DD)", date, { date = it }, placeholder = "2026-12-21",
                            keyboardOptions = KeyboardOptions(
                                keyboardType = KeyboardType.Number, imeAction = ImeAction.Done,
                            ),
                        )
                    }
                }
            }
        }
        if (error != null) {
            Spacer(Modifier.height(12.dp))
            ErrorCard(error!!)
        }
        Spacer(Modifier.height(14.dp))
        MsdPrimaryButton(
            text = if (busy) "Creating…" else "Create and enter marks",
            enabled = !busy && assignment != null && type != null,
            onClick = { create() },
        )
        Spacer(Modifier.height(8.dp))
        Text(
            "The assessment starts as a draft in the current term. Students see marks only " +
                "after you submit, the office approves, and the office publishes.",
            style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
        )
    }
}

private data class MarkDraft(val text: String, val absent: Boolean, val exempt: Boolean)

@Composable
private fun MarksEntryScreen(state: PortalState, assessmentId: String, onBack: () -> Unit) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    var assessment by remember { mutableStateOf<Assessment?>(null) }
    var drafts by remember { mutableStateOf<Map<String, MarkDraft>>(emptyMap()) }
    var loading by remember { mutableStateOf(true) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var notice by remember { mutableStateOf<String?>(null) }
    var missingIds by remember { mutableStateOf<Set<String>>(emptySet()) }
    var dirty by remember { mutableStateOf(false) }

    fun apply(a: Assessment) {
        assessment = a
        drafts = a.marks.associate {
            it.studentId to MarkDraft(
                text = it.marksObtained?.let { m -> formatMarks(m) } ?: "",
                absent = it.absent, exempt = it.exempt,
            )
        }
        dirty = false
        missingIds = emptySet()
    }

    suspend fun load() {
        loading = true
        try {
            apply(parseAssessment(state.api.get("/v1/assessments/$assessmentId")))
            error = null
        } catch (e: SessionExpiredException) {
            state.onSessionExpired()
        } catch (e: Exception) {
            error = e.message
        } finally {
            loading = false
        }
    }
    LaunchedEffect(assessmentId) { load() }

    val a = assessment
    val editable = a?.isEditable == true

    /** Client-side validation mirroring the server: 0..max, absent/exempt carry no marks. */
    fun validate(): String? {
        if (a == null) return "Assessment not loaded."
        for (entry in a.marks) {
            val d = drafts[entry.studentId] ?: continue
            if (d.absent && d.exempt) return "${entry.displayName} cannot be both absent and exempt."
            if (d.absent || d.exempt) continue
            if (d.text.isBlank()) continue
            val value = d.text.trim().toDoubleOrNull()
                ?: return "Marks for ${entry.displayName} must be a number."
            if (value < 0 || value > a.maxMarks) {
                return "Marks for ${entry.displayName} must be between 0 and ${formatMarks(a.maxMarks)}."
            }
        }
        return null
    }

    fun payload(): List<Map<String, Any?>> = (a?.marks ?: emptyList()).mapNotNull { entry ->
        val d = drafts[entry.studentId] ?: return@mapNotNull null
        when {
            d.absent -> mapOf<String, Any?>("student_id" to entry.studentId, "absent" to true)
            d.exempt -> mapOf<String, Any?>("student_id" to entry.studentId, "exempt" to true)
            d.text.isNotBlank() -> mapOf<String, Any?>(
                "student_id" to entry.studentId,
                "marks_obtained" to d.text.trim().toDouble(),
            )
            else -> null
        }
    }

    suspend fun saveDraft() {
        val updated = state.api.put(
            "/v1/assessments/$assessmentId/marks", mapOf("marks" to payload()),
        )
        apply(parseAssessment(updated))
    }

    DetailHeader("Marks", a?.let { "${it.subject ?: ""} · ${it.classLabel}" }, onBack = onBack)
    ContentSheet {
        RefreshRow("Draft marks are saved on the server", loading) { scope.launch { load() } }
        Spacer(Modifier.height(8.dp))
        when {
            loading && a == null -> LoadingCard("Loading marks…")
            a == null -> ErrorCard(error ?: "Could not load this assessment.") { scope.launch { load() } }
            else -> {
                val entered = drafts.values.count { it.absent || it.exempt || it.text.isNotBlank() }
                MsdCard {
                    Column {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(
                                a.title, style = MaterialTheme.typography.titleMedium,
                                color = colors.textPrimary, modifier = Modifier.weight(1f),
                            )
                            MsdStatusPill(
                                assessmentStatusLabel(a.status),
                                when (a.status) {
                                    "published" -> PillTone.Success
                                    "draft" -> PillTone.Warning
                                    else -> PillTone.Info
                                },
                            )
                        }
                        Spacer(Modifier.height(6.dp))
                        Text(
                            listOfNotNull(
                                a.subject, a.classLabel, a.assessmentType,
                                "Max ${formatMarks(a.maxMarks)}", a.termName,
                                a.assessmentDate?.let { formatDate(it) },
                            ).joinToString(" · "),
                            style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
                        )
                        Spacer(Modifier.height(6.dp))
                        Text(
                            "Entered $entered of ${a.marks.size} students" +
                                if (editable && dirty) " · Unsaved changes — not submitted" else "",
                            style = MaterialTheme.typography.bodyMedium,
                            color = if (editable && dirty) colors.warningText else colors.textPrimary,
                        )
                        if (!a.returnRemarks.isNullOrBlank() && editable) {
                            Spacer(Modifier.height(6.dp))
                            Text(
                                "Returned by the office: ${a.returnRemarks}. Edit and submit again.",
                                style = MaterialTheme.typography.bodyMedium, color = colors.warningText,
                            )
                        }
                        if (!editable) {
                            Spacer(Modifier.height(6.dp))
                            Text(
                                when (a.status) {
                                    "submitted" -> "Submitted for review. The school office approves and publishes; " +
                                        "marks cannot be edited unless the office returns them."
                                    "approved" -> "Approved by the school office. Publication is a separate office action; " +
                                        "students cannot see these marks yet."
                                    "published" -> "Published (version ${a.publicationVersion}). Students and parents can " +
                                        "see these marks. Corrections are made by the school office."
                                    else -> "Read-only in this state."
                                },
                                style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                            )
                        }
                    }
                }
                if (notice != null) {
                    Spacer(Modifier.height(12.dp))
                    MsdCard { Text(notice!!, style = MaterialTheme.typography.bodyMedium, color = colors.successText) }
                }
                if (error != null) {
                    Spacer(Modifier.height(12.dp))
                    ErrorCard(error!!)
                }
                if (missingIds.isNotEmpty()) {
                    val names = a.marks.filter { it.studentId in missingIds }.joinToString(", ") { it.displayName }
                    Spacer(Modifier.height(12.dp))
                    MsdCard {
                        Column {
                            Text(
                                "Still missing marks — enter a score, absent, or exempt for:",
                                style = MaterialTheme.typography.titleSmall, color = colors.error,
                            )
                            Spacer(Modifier.height(4.dp))
                            Text(names, style = MaterialTheme.typography.bodyMedium, color = colors.textPrimary)
                        }
                    }
                }
                Spacer(Modifier.height(14.dp))

                a.marks.forEach { entry ->
                    val d = drafts[entry.studentId] ?: MarkDraft("", false, false)
                    val highlighted = entry.studentId in missingIds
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
                                        when {
                                            entry.absent -> "Absent"
                                            entry.exempt -> "Exempt"
                                            entry.marksObtained != null ->
                                                "${formatMarks(entry.marksObtained)} / ${formatMarks(a.maxMarks)}" +
                                                    (entry.percentage?.let { " · ${formatPercent(it)}" } ?: "")
                                            else -> "Not entered"
                                        },
                                        when {
                                            entry.absent -> PillTone.Error
                                            entry.exempt -> PillTone.Neutral
                                            entry.marksObtained != null -> PillTone.Success
                                            else -> PillTone.Warning
                                        },
                                    )
                                }
                            }
                            if (editable) {
                                Spacer(Modifier.height(10.dp))
                                Row(
                                    Modifier.fillMaxWidth(),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                                ) {
                                    Box(Modifier.weight(1.2f)) {
                                        MsdField(
                                            label = "Marks / ${formatMarks(a.maxMarks)}",
                                            value = d.text,
                                            onValueChange = { value ->
                                                drafts = drafts + (entry.studentId to d.copy(
                                                    text = value, absent = false, exempt = false,
                                                ))
                                                dirty = true
                                                missingIds = missingIds - entry.studentId
                                            },
                                            placeholder = "0–${formatMarks(a.maxMarks)}",
                                            keyboardOptions = KeyboardOptions(
                                                keyboardType = KeyboardType.Decimal,
                                                imeAction = ImeAction.Next,
                                            ),
                                        )
                                    }
                                    ToggleBox("Absent", d.absent) {
                                        drafts = drafts + (entry.studentId to d.copy(
                                            absent = !d.absent, exempt = false,
                                            text = if (!d.absent) "" else d.text,
                                        ))
                                        dirty = true
                                        missingIds = missingIds - entry.studentId
                                    }
                                    ToggleBox("Exempt", d.exempt) {
                                        drafts = drafts + (entry.studentId to d.copy(
                                            exempt = !d.exempt, absent = false,
                                            text = if (!d.exempt) "" else d.text,
                                        ))
                                        dirty = true
                                        missingIds = missingIds - entry.studentId
                                    }
                                }
                            }
                        }
                    }
                    Spacer(Modifier.height(10.dp))
                }

                if (editable) {
                    Spacer(Modifier.height(4.dp))
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Box(Modifier.weight(1f)) {
                            MsdSecondaryButton(if (busy) "Saving…" else "Save draft", onClick = {
                                if (!busy) {
                                    val problem = validate()
                                    if (problem != null) {
                                        error = problem
                                    } else {
                                        busy = true; error = null; notice = null
                                        scope.launch {
                                            try {
                                                saveDraft()
                                                notice = "Draft marks saved on the server. Not submitted yet."
                                            } catch (e: SessionExpiredException) {
                                                state.onSessionExpired()
                                            } catch (e: Exception) {
                                                error = "Draft could not be saved: ${e.message} " +
                                                    "Your entries are kept on this screen — not submitted."
                                            } finally {
                                                busy = false
                                            }
                                        }
                                    }
                                }
                            })
                        }
                        Box(Modifier.weight(1f)) {
                            MsdPrimaryButton(
                                text = if (busy) "Submitting…" else "Submit for review",
                                enabled = !busy,
                                onClick = {
                                    val problem = validate()
                                    if (problem != null) {
                                        error = problem
                                    } else {
                                        busy = true; error = null; notice = null
                                        scope.launch {
                                            try {
                                                if (dirty) saveDraft()
                                                val submitted = state.api.post(
                                                    "/v1/assessments/$assessmentId/submit-review",
                                                )
                                                apply(parseAssessment(submitted))
                                                notice = "Submitted for review. The school office will " +
                                                    "approve and publish; students cannot see marks yet."
                                                state.loadDashboard()
                                            } catch (e: SessionExpiredException) {
                                                state.onSessionExpired()
                                            } catch (e: ApiException) {
                                                if (e.missingStudentIds.isNotEmpty()) {
                                                    missingIds = e.missingStudentIds.toSet()
                                                    error = "Not submitted: ${e.missingStudentIds.size} " +
                                                        "student(s) still need marks, absent, or exempt."
                                                } else {
                                                    error = "Not submitted: ${e.message} " +
                                                        "Your entries are kept on this screen — retry when ready."
                                                }
                                            } catch (e: Exception) {
                                                error = "Not submitted: ${e.message} " +
                                                    "Your entries are kept on this screen — retry when ready."
                                            } finally {
                                                busy = false
                                            }
                                        }
                                    }
                                },
                            )
                        }
                    }
                    Spacer(Modifier.height(8.dp))
                    Text(
                        "Absent and exempt are recorded distinctly — they are never counted as 0. " +
                            "A scored 0 is a real mark.",
                        style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                    )
                }
            }
        }
    }
}

@Composable
private fun ToggleBox(label: String, selected: Boolean, onClick: () -> Unit) {
    val colors = MsdThemeTokens.colors
    Box(
        Modifier.heightIn(min = 56.dp)
            .clip(RoundedCornerShape(MsdRadius.field))
            .background(if (selected) colors.accentSurface else colors.surfaceSubtle)
            .border(
                if (selected) 2.dp else 1.dp,
                if (selected) colors.primary else colors.outline,
                RoundedCornerShape(MsdRadius.field),
            )
            .clickable(onClick = onClick)
            .semantics { contentDescription = "$label ${if (selected) "selected" else "not selected"}" }
            .padding(horizontal = 12.dp, vertical = 14.dp),
        contentAlignment = Alignment.Center,
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            if (selected) {
                Icon(Icons.Outlined.CheckCircle, contentDescription = null, tint = colors.accentText, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(6.dp))
            }
            Text(
                label, style = MaterialTheme.typography.labelLarge,
                color = if (selected) colors.accentText else colors.textSecondary,
                fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal,
            )
        }
    }
}

// ------------------------------------------------------- Academics hub

@Composable
fun AcademicsHubScreen(
    state: PortalState,
    onBack: () -> Unit,
    onHomework: () -> Unit,
    onResults: () -> Unit,
) {
    val colors = MsdThemeTokens.colors
    val role = state.activeRole
    val child = state.selectedChild
    val counts = if (role == "guardian") child?.homework else state.dashboard?.homework
    val latest = if (role == "guardian") child?.latestResult else state.dashboard?.latestResult
    val who = if (role == "guardian") child?.displayName else state.user?.displayName
    DetailHeader("Academics", who, onBack = onBack)
    ContentSheet {
        MsdCard(onClick = onHomework) {
            Column {
                MsdListRow(
                    title = "Homework",
                    subtitle = counts?.let {
                        "${it.pending} pending" +
                            (if (it.overdue > 0) " · ${it.overdue} overdue" else "") +
                            " · ${it.done} done"
                    } ?: "Set by teachers for your class",
                    icon = Icons.AutoMirrored.Outlined.Assignment,
                    pill = counts?.let { "${it.pending} pending" to if (it.overdue > 0) PillTone.Error else PillTone.Info },
                    showChevron = true,
                )
            }
        }
        Spacer(Modifier.height(12.dp))
        MsdCard(onClick = onResults) {
            Column {
                MsdListRow(
                    title = "Results & report card",
                    subtitle = latest?.let {
                        "${it.term ?: "Latest term"} · ${formatPercent(it.overallPercentage)}" +
                            (it.overallGrade?.let { g -> " · Grade $g" } ?: "")
                    } ?: "Only results published by the school",
                    icon = Icons.AutoMirrored.Outlined.MenuBook,
                    pill = latest?.overallPercentage?.let { formatPercent(it) to PillTone.Success },
                    showChevron = true,
                )
            }
        }
        Spacer(Modifier.height(12.dp))
        Text(
            "Marks appear only after the school approves and publishes them. " +
                "Absent/exempt are shown distinctly, never as 0.",
            style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
        )
    }
}

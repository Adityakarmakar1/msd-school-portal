package `in`.msdpublicschool.portal

/**
 * Typed models + parsers for the M2/M3 API contracts
 * (docs/M2_API_CONTRACT.md, docs/M3_API_CONTRACT.md).
 * Parsing is defensive: missing data stays null/empty — never fabricated.
 */

data class UserInfo(
    val id: String,
    val displayName: String,
    val identifier: String,
    val roles: List<String>,
    val activeRole: String?,
)

fun parseUser(obj: Map<String, Any?>): UserInfo = UserInfo(
    id = obj.strOr("id"),
    displayName = obj.strOr("display_name", "MSD Portal user"),
    identifier = obj.strOr("identifier"),
    roles = obj.strList("roles"),
    activeRole = obj.str("active_role"),
)

/** Human label for a server role name. Guardian is shown as "Parent" per UI spec. */
fun roleLabel(role: String): String = when (role) {
    "student" -> "Student"
    "guardian" -> "Parent"
    "teacher" -> "Teacher"
    "school_admin" -> "School Admin"
    "principal" -> "Principal"
    "accounts" -> "Accounts"
    else -> role.replace('_', ' ').replaceFirstChar { it.uppercase() }
}

fun roleSubtitle(role: String): String = when (role) {
    "student" -> "Homework, results, attendance, notices and fees (read-only)"
    "guardian" -> "Your linked children's homework, results, attendance and fees"
    "teacher" -> "Assigned classes, homework, marks and attendance"
    "school_admin" -> "School overview, attendance, notices and fees summary"
    "principal" -> "Read-only school overview"
    "accounts" -> "Fees collections, outstanding dues and receipts summary"
    else -> "School portal"
}

data class AttendanceSummary(
    val present: Int,
    val absent: Int,
    val late: Int,
    val leave: Int,
    val total: Int,
    /** Explicit null when there are no submitted days — never shown as 0/100. */
    val percentage: Double?,
)

fun parseAttendanceSummary(obj: Map<String, Any?>?): AttendanceSummary? {
    if (obj == null) return null
    return AttendanceSummary(
        present = obj.intOr("present"),
        absent = obj.intOr("absent"),
        late = obj.intOr("late"),
        leave = obj.intOr("leave"),
        total = obj.intOr("total"),
        percentage = obj.double("percentage"),
    )
}

data class Period(
    val id: String,
    val subject: String,
    val teacher: String?,
    val sectionLabel: String,
    val periodNo: Int,
    val startTime: String,
    val endTime: String,
    val room: String?,
)

fun parsePeriod(obj: Map<String, Any?>): Period = Period(
    id = obj.strOr("id"),
    subject = obj.strOr("subject", "Period"),
    teacher = obj.str("teacher"),
    sectionLabel = listOfNotNull(obj.str("grade"), obj.str("section")).joinToString("-"),
    periodNo = obj.intOr("period_no"),
    startTime = obj.strOr("start_time"),
    endTime = obj.strOr("end_time"),
    room = obj.str("room"),
)

data class StudentBlock(
    val studentId: String,
    val displayName: String,
    val admissionNo: String?,
    val sectionId: String?,
    val grade: String?,
    val section: String?,
    val attendance: AttendanceSummary?,
    val todayTimetable: List<Period>,
    val relationship: String? = null,
    val homework: HomeworkCounts? = null,
    val latestResult: LatestResult? = null,
    // M5: per-student dues summary; canPay only present on guardian child blocks.
    val fees: FeesSummary? = null,
    val canPay: Boolean? = null,
) {
    val classLabel: String
        get() = listOfNotNull(grade, section).joinToString("-").ifBlank { "Class not assigned" }
}

fun parseStudentBlock(obj: Map<String, Any?>): StudentBlock = StudentBlock(
    studentId = obj.strOr("student_id"),
    displayName = obj.strOr("display_name", "Student"),
    admissionNo = obj.str("admission_no"),
    sectionId = obj.str("section_id"),
    grade = obj.str("grade"),
    section = obj.str("section"),
    attendance = parseAttendanceSummary(obj.obj("attendance")),
    todayTimetable = obj.arr("today_timetable").mapNotNull { it.asObj() }.map(::parsePeriod),
    relationship = obj.str("relationship"),
    homework = parseHomeworkCounts(obj.obj("homework")),
    latestResult = parseLatestResult(obj.obj("latest_result")),
    fees = parseFeesSummary(obj.obj("fees")),
    canPay = obj["can_pay"] as? Boolean,
)

data class Notice(
    val id: String,
    val title: String,
    val body: String,
    val category: String,
    val audienceLabel: String?,
    val pinned: Boolean,
    val requiresAck: Boolean,
    val author: String?,
    val publishedAt: String?,
    val isRead: Boolean,
    val acknowledgedAt: String?,
    val isExpired: Boolean,
)

fun parseNotice(obj: Map<String, Any?>): Notice = Notice(
    id = obj.strOr("id"),
    title = obj.strOr("title", "Notice"),
    body = obj.strOr("body"),
    category = obj.strOr("category", "general"),
    audienceLabel = obj.str("audience_label"),
    pinned = obj.bool("pinned"),
    requiresAck = obj.bool("requires_ack"),
    author = obj.str("author"),
    publishedAt = obj.str("published_at") ?: obj.str("publish_at"),
    isRead = obj.bool("is_read"),
    acknowledgedAt = obj.str("acknowledged_at"),
    isExpired = obj.bool("is_expired"),
)

data class AppNotification(
    val id: String,
    val category: String,
    val title: String,
    val body: String,
    val isRead: Boolean,
    val createdAt: String?,
    val deliveryStatus: String?,
)

fun parseNotification(obj: Map<String, Any?>): AppNotification = AppNotification(
    id = obj.strOr("id"),
    category = obj.strOr("category", "system"),
    title = obj.strOr("title", "Notification"),
    body = obj.strOr("body"),
    isRead = obj.bool("is_read"),
    createdAt = obj.str("created_at"),
    deliveryStatus = obj.str("delivery_status"),
)

data class CalendarEvent(
    val id: String,
    val title: String,
    val description: String?,
    val category: String,
    val startsAt: String,
    val endsAt: String?,
    val allDay: Boolean,
    val location: String?,
    val audienceLabel: String?,
)

fun parseCalendarEvent(obj: Map<String, Any?>): CalendarEvent = CalendarEvent(
    id = obj.strOr("id"),
    title = obj.strOr("title", "Event"),
    description = obj.str("description"),
    category = obj.strOr("category", "event"),
    startsAt = obj.strOr("starts_at"),
    endsAt = obj.str("ends_at"),
    allDay = obj.bool("all_day"),
    location = obj.str("location"),
    audienceLabel = obj.str("audience_label"),
)

/** One section-day of attendance (pending list / assigned-section summary). */
data class SectionDay(
    val sectionId: String,
    val grade: String?,
    val section: String?,
    val date: String?,
    val sessionId: String?,
    val status: String, // not_started | draft | submitted | locked
    val present: Int,
    val absent: Int,
    val late: Int,
    val leave: Int,
    val marked: Int,
    val unmarked: Int,
    val total: Int,
) {
    val classLabel: String
        get() = listOfNotNull(grade, section).joinToString("-").ifBlank { "Section" }
}

fun parseSectionDay(obj: Map<String, Any?>): SectionDay {
    val counts = obj.obj("counts") ?: emptyMap()
    return SectionDay(
        sectionId = obj.strOr("section_id"),
        grade = obj.str("grade"),
        section = obj.str("section"),
        date = obj.str("date"),
        sessionId = obj.str("session_id"),
        status = obj.strOr("status", "not_started"),
        present = counts.intOr("present"),
        absent = counts.intOr("absent"),
        late = counts.intOr("late"),
        leave = counts.intOr("leave"),
        marked = counts.intOr("marked"),
        unmarked = counts.intOr("unmarked"),
        total = counts.intOr("total"),
    )
}

data class AssignedSection(
    val sectionId: String,
    val grade: String?,
    val section: String?,
    val subjects: List<String>,
    val isClassTeacher: Boolean,
    val studentCount: Int?,
    val attendanceToday: SectionDay?,
) {
    val classLabel: String
        get() = listOfNotNull(grade, section).joinToString("-").ifBlank { "Section" }
}

fun parseAssignedSection(obj: Map<String, Any?>): AssignedSection = AssignedSection(
    sectionId = obj.strOr("section_id"),
    grade = obj.str("grade"),
    section = obj.str("section"),
    subjects = obj.strList("subjects"),
    isClassTeacher = obj.bool("is_class_teacher"),
    studentCount = obj.int("student_count"),
    attendanceToday = obj.obj("attendance_today")?.let(::parseSectionDay),
)

data class Dashboard(
    val role: String,
    val date: String?,
    val unreadNotifications: Int,
    val unreadNotices: Int,
    val latestNotices: List<Notice>,
    val upcomingEvents: List<CalendarEvent>,
    val student: StudentBlock?,
    val children: List<StudentBlock>,
    val assignedSections: List<AssignedSection>,
    val pendingAttendance: List<SectionDay>,
    val todayTimetable: List<Period>,
    // Admin/principal/accounts aggregates (null when the role shape omits them).
    val readOnly: Boolean,
    val students: Int?,
    val guardians: Int?,
    val staff: Int?,
    val sections: Int?,
    val subjects: Int?,
    val pendingInvites: Int?,
    val attendanceToday: Map<String, Any?>?,
    val noticesPublished: Int?,
    val noticesDrafts: Int?,
    val upcomingEventsCount: Int?,
    // M4 additions (null/empty when the role shape omits them, e.g. accounts).
    val homework: HomeworkCounts? = null,
    val latestResult: LatestResult? = null,
    val teacherHomework: TeacherHomeworkSummary? = null,
    val assessmentCounts: Map<String, Int> = emptyMap(),
    val homeworkCounts: Map<String, Int> = emptyMap(),
    val assessmentsAwaitingApproval: Int? = null,
    val assessmentsAwaitingPublication: Int? = null,
    // M5: student dues summary, or staff finance summary (shape differs by role;
    // teacher dashboard carries no fee keys at all, so both stay null there).
    val fees: FeesSummary? = null,
    val finance: FinanceSummary? = null,
)

fun parseDashboard(obj: Map<String, Any?>): Dashboard {
    val notices = obj.obj("notices")
    val feesObj = obj.obj("fees")
    return Dashboard(
        role = obj.strOr("role"),
        date = obj.str("date"),
        unreadNotifications = obj.intOr("unread_notifications"),
        unreadNotices = obj.intOr("unread_notices"),
        latestNotices = obj.arr("latest_notices").mapNotNull { it.asObj() }.map(::parseNotice),
        upcomingEvents = obj.arr("upcoming_events").mapNotNull { it.asObj() }.map(::parseCalendarEvent),
        student = obj.obj("student")?.let(::parseStudentBlock),
        children = obj.arr("children").mapNotNull { it.asObj() }.map(::parseStudentBlock),
        assignedSections = obj.arr("assigned_sections").mapNotNull { it.asObj() }.map(::parseAssignedSection),
        pendingAttendance = obj.arr("pending_attendance").mapNotNull { it.asObj() }.map(::parseSectionDay),
        todayTimetable = obj.arr("today_timetable").mapNotNull { it.asObj() }.map(::parsePeriod),
        readOnly = obj.bool("read_only"),
        students = obj.int("students"),
        guardians = obj.int("guardians"),
        staff = obj.int("staff"),
        sections = obj.int("sections"),
        subjects = obj.int("subjects"),
        pendingInvites = obj.int("pending_invites"),
        attendanceToday = obj.obj("attendance_today"),
        noticesPublished = notices?.int("published"),
        noticesDrafts = notices?.int("drafts"),
        upcomingEventsCount = obj.int("upcoming_events_count"),
        homework = parseHomeworkCounts(obj.obj("homework")),
        latestResult = parseLatestResult(obj.obj("latest_result")),
        teacherHomework = parseTeacherHomeworkSummary(obj.obj("homework_summary")),
        assessmentCounts = parseCountMap(obj.obj("assessments")),
        homeworkCounts = parseCountMap(obj.obj("homework")),
        assessmentsAwaitingApproval = obj.int("assessments_awaiting_approval"),
        assessmentsAwaitingPublication = obj.int("assessments_awaiting_publication"),
        fees = if (feesObj?.containsKey("outstanding_paise") == true) {
            parseFeesSummary(feesObj)
        } else null,
        finance = if (feesObj?.containsKey("collections_today_paise") == true) {
            parseFinanceSummary(feesObj)
        } else null,
    )
}

data class AttendanceRecord(
    val date: String,
    val status: String,
    val sessionStatus: String?,
    val note: String?,
)

data class AttendanceDetail(
    val studentId: String,
    val displayName: String,
    val admissionNo: String?,
    val grade: String?,
    val section: String?,
    val summary: AttendanceSummary?,
    val records: List<AttendanceRecord>,
)

fun parseAttendanceDetail(obj: Map<String, Any?>): AttendanceDetail = AttendanceDetail(
    studentId = obj.strOr("student_id"),
    displayName = obj.strOr("display_name", "Student"),
    admissionNo = obj.str("admission_no"),
    grade = obj.str("grade"),
    section = obj.str("section"),
    summary = parseAttendanceSummary(obj.obj("summary")),
    records = obj.arr("records").mapNotNull { it.asObj() }.map {
        AttendanceRecord(
            date = it.strOr("date"),
            status = it.strOr("status"),
            sessionStatus = it.str("session_status"),
            note = it.str("note"),
        )
    },
)

data class RosterEntry(
    val studentId: String,
    val displayName: String,
    val admissionNo: String?,
    val status: String?, // null = unmarked
    val note: String?,
)

data class RegisterSession(
    val id: String,
    val sectionId: String,
    val grade: String?,
    val section: String?,
    val date: String?,
    val status: String, // draft | submitted | locked
    val roster: List<RosterEntry>,
    val submittedAt: String?,
) {
    val classLabel: String
        get() = listOfNotNull(grade, section).joinToString("-").ifBlank { "Section" }
    val isEditable: Boolean get() = status == "draft"
}

fun parseRegisterSession(obj: Map<String, Any?>): RegisterSession = RegisterSession(
    id = obj.strOr("id"),
    sectionId = obj.strOr("section_id"),
    grade = obj.str("grade"),
    section = obj.str("section"),
    date = obj.str("date"),
    status = obj.strOr("status", "draft"),
    roster = obj.arr("roster").mapNotNull { it.asObj() }.map {
        RosterEntry(
            studentId = it.strOr("student_id"),
            displayName = it.strOr("display_name", "Student"),
            admissionNo = it.str("admission_no"),
            status = it.str("status"),
            note = it.str("note"),
        )
    },
    submittedAt = obj.str("submitted_at"),
)

// --------------------------------------------------------------------- M4
// Homework, assessments/marks, published results, report cards
// (docs/M4_API_CONTRACT.md). Missing data stays null — never fabricated.

data class HomeworkCounts(val pending: Int, val overdue: Int, val done: Int, val total: Int)

fun parseHomeworkCounts(obj: Map<String, Any?>?): HomeworkCounts? {
    if (obj == null || !obj.containsKey("pending")) return null
    return HomeworkCounts(obj.intOr("pending"), obj.intOr("overdue"), obj.intOr("done"), obj.intOr("total"))
}

data class LatestResult(
    val termId: String?, val term: String?, val overallPercentage: Double?,
    val overallGrade: String?, val gradeBandsAreDemo: Boolean, val publishedAssessments: Int,
)

fun parseLatestResult(obj: Map<String, Any?>?): LatestResult? {
    if (obj == null) return null
    return LatestResult(
        obj.str("term_id"), obj.str("term"), obj.double("overall_percentage"),
        obj.str("overall_grade"), obj.bool("grade_bands_are_demo"), obj.intOr("published_assessments"),
    )
}

data class TeacherHomeworkSummary(
    val published: Int, val drafts: Int, val archived: Int,
    val expectedSubmissions: Int, val doneSubmissions: Int,
    val pendingSubmissions: Int, val overdueItems: Int,
)

fun parseTeacherHomeworkSummary(obj: Map<String, Any?>?): TeacherHomeworkSummary? {
    if (obj == null) return null
    return TeacherHomeworkSummary(
        obj.intOr("published"), obj.intOr("drafts"), obj.intOr("archived"),
        obj.intOr("expected_submissions"), obj.intOr("done_submissions"),
        obj.intOr("pending_submissions"), obj.intOr("overdue_items"),
    )
}

fun parseCountMap(obj: Map<String, Any?>?): Map<String, Int> =
    obj?.entries?.mapNotNull { (k, v) -> (v as? Number)?.let { k to it.toInt() } }?.toMap() ?: emptyMap()

data class HomeworkStatus(
    val status: String, // pending | done
    val isOverdue: Boolean, val isLate: Boolean,
    val submissionText: String?, val submissionVersion: Int,
    val submittedAt: String?, val doneAt: String?,
)

fun parseHomeworkStatus(obj: Map<String, Any?>?): HomeworkStatus? {
    if (obj == null) return null
    return HomeworkStatus(
        obj.strOr("status", "pending"), obj.bool("is_overdue"), obj.bool("is_late"),
        obj.str("submission_text"), obj.intOr("submission_version"),
        obj.str("submitted_at"), obj.str("done_at"),
    )
}

data class HomeworkRosterEntry(
    val studentId: String, val displayName: String, val admissionNo: String?,
    val status: HomeworkStatus,
)

data class Homework(
    val id: String, val sectionId: String, val section: String?, val grade: String?,
    val subjectId: String, val subject: String?, val teacher: String?,
    val title: String, val description: String?, val dueDate: String?,
    val isOverdue: Boolean, val submissionType: String, val status: String,
    val attachmentsStatus: String?, val publishedAt: String?,
    val completionTotal: Int?, val completionDone: Int?,
    val completionPending: Int?, val completionOverdue: Int?,
    val students: List<HomeworkRosterEntry>,
    val studentStatus: HomeworkStatus?,
) {
    val classLabel: String get() = listOfNotNull(grade, section).joinToString("-").ifBlank { "Section" }
    /** Display state for a student context: pending / overdue / done (+late). */
    val displayState: String
        get() = when {
            studentStatus?.status == "done" -> if (studentStatus.isLate) "done_late" else "done"
            studentStatus?.isOverdue == true || isOverdue -> "overdue"
            else -> "pending"
        }
}

fun parseHomework(obj: Map<String, Any?>): Homework {
    val completion = obj.obj("completion")
    return Homework(
        id = obj.strOr("id"), sectionId = obj.strOr("section_id"),
        section = obj.str("section"), grade = obj.str("grade"),
        subjectId = obj.strOr("subject_id"), subject = obj.str("subject"),
        teacher = obj.str("teacher"), title = obj.strOr("title", "Homework"),
        description = obj.str("description"), dueDate = obj.str("due_date"),
        isOverdue = obj.bool("is_overdue"),
        submissionType = obj.strOr("submission_type", "offline"),
        status = obj.strOr("status", "published"),
        attachmentsStatus = obj.str("attachments_status"),
        publishedAt = obj.str("published_at"),
        completionTotal = completion?.int("total"), completionDone = completion?.int("done"),
        completionPending = completion?.int("pending"), completionOverdue = completion?.int("overdue"),
        students = obj.arr("students").mapNotNull { it.asObj() }.map {
            HomeworkRosterEntry(
                it.strOr("student_id"), it.strOr("display_name", "Student"), it.str("admission_no"),
                parseHomeworkStatus(it) ?: HomeworkStatus("pending", false, false, null, 0, null, null),
            )
        },
        studentStatus = parseHomeworkStatus(obj.obj("student_status")),
    )
}

fun homeworkStateLabel(state: String): String = when (state) {
    "done" -> "Done"; "done_late" -> "Done (late)"; "overdue" -> "Overdue"
    "draft" -> "Draft"; "published" -> "Published"; "archived" -> "Archived"
    else -> "Pending"
}

data class ResultItem(
    val assessmentId: String, val title: String, val subject: String?,
    val assessmentType: String?, val assessmentDate: String?,
    val state: String?, val absent: Boolean, val exempt: Boolean,
    val marksObtained: Double?, val maxMarks: Double?,
    val percentage: Double?, val grade: String?, val publicationVersion: Int,
)

fun parseResultItem(obj: Map<String, Any?>): ResultItem = ResultItem(
    obj.strOr("assessment_id"), obj.strOr("title", "Assessment"), obj.str("subject"),
    obj.str("assessment_type"), obj.str("assessment_date"), obj.str("state"),
    obj.bool("absent"), obj.bool("exempt"), obj.double("marks_obtained"),
    obj.double("max_marks"), obj.double("percentage"), obj.str("grade"),
    obj.intOr("publication_version"),
)

data class ReportSubject(
    val subject: String?, val assessments: List<ResultItem>,
    val marksObtained: Double?, val maxMarks: Double?,
    val percentage: Double?, val grade: String?,
    val absentCount: Int, val exemptCount: Int,
)

data class ReportCard(
    val studentId: String, val displayName: String, val admissionNo: String?,
    val grade: String?, val section: String?, val termName: String?,
    val subjects: List<ReportSubject>,
    val totalObtained: Double?, val totalMax: Double?,
    val overallPercentage: Double?, val overallGrade: String?,
    val gradeBandsAreDemo: Boolean, val gradeBandsNote: String?,
    val attendancePercentage: Double?, val rankStatus: String?,
    val publishedAssessments: Int,
)

fun parseReportCard(obj: Map<String, Any?>): ReportCard = ReportCard(
    studentId = obj.strOr("student_id"), displayName = obj.strOr("display_name", "Student"),
    admissionNo = obj.str("admission_no"), grade = obj.str("grade"), section = obj.str("section"),
    termName = obj.obj("term")?.str("name"),
    subjects = obj.arr("subjects").mapNotNull { it.asObj() }.map {
        ReportSubject(
            it.str("subject"),
            it.arr("assessments").mapNotNull { a -> a.asObj() }.map(::parseResultItem),
            it.double("marks_obtained"), it.double("max_marks"), it.double("percentage"),
            it.str("grade"), it.intOr("absent_count"), it.intOr("exempt_count"),
        )
    },
    totalObtained = obj.double("total_marks_obtained"), totalMax = obj.double("total_max_marks"),
    overallPercentage = obj.double("overall_percentage"), overallGrade = obj.str("overall_grade"),
    gradeBandsAreDemo = obj.bool("grade_bands_are_demo"), gradeBandsNote = obj.str("grade_bands_note"),
    attendancePercentage = obj.double("attendance_percentage"),
    rankStatus = obj.str("rank_status"),
    publishedAssessments = obj.intOr("published_assessments"),
)

data class TeacherAssignment(
    val sectionId: String, val grade: String?, val section: String?,
    val subjectId: String, val subject: String?, val isClassTeacher: Boolean,
) {
    val classLabel: String get() = listOfNotNull(grade, section).joinToString("-").ifBlank { "Section" }
    val label: String get() = "$classLabel · ${subject ?: "Subject"}"
}

fun parseTeacherAssignment(obj: Map<String, Any?>): TeacherAssignment = TeacherAssignment(
    obj.strOr("section_id"), obj.str("grade"), obj.str("section"),
    obj.strOr("subject_id"), obj.str("subject"), obj.bool("is_class_teacher"),
)

data class AssessmentType(val id: String, val name: String, val code: String, val isDemo: Boolean)

fun parseAssessmentType(obj: Map<String, Any?>): AssessmentType = AssessmentType(
    obj.strOr("id"), obj.strOr("name", "Assessment"), obj.strOr("code"), obj.bool("is_demo"),
)

data class MarkEntry(
    val studentId: String, val displayName: String, val admissionNo: String?,
    val entered: Boolean, val state: String?, val absent: Boolean, val exempt: Boolean,
    val marksObtained: Double?, val maxMarks: Double?, val percentage: Double?,
)

data class Assessment(
    val id: String, val sectionId: String, val section: String?, val grade: String?,
    val subjectId: String, val subject: String?, val termName: String?,
    val assessmentType: String?, val title: String, val maxMarks: Double,
    val assessmentDate: String?, val status: String, val returnRemarks: String?,
    val publicationVersion: Int, val marks: List<MarkEntry>,
    val enteredCount: Int?, val missingCount: Int?, val totalStudents: Int?,
) {
    val classLabel: String get() = listOfNotNull(grade, section).joinToString("-").ifBlank { "Section" }
    val isEditable: Boolean get() = status == "draft"
}

fun parseAssessment(obj: Map<String, Any?>): Assessment {
    val summary = obj.obj("entry_summary")
    return Assessment(
        id = obj.strOr("id"), sectionId = obj.strOr("section_id"),
        section = obj.str("section"), grade = obj.str("grade"),
        subjectId = obj.strOr("subject_id"), subject = obj.str("subject"),
        termName = obj.obj("term")?.str("name"),
        assessmentType = obj.str("assessment_type"), title = obj.strOr("title", "Assessment"),
        maxMarks = obj.double("max_marks") ?: 0.0,
        assessmentDate = obj.str("assessment_date"),
        status = obj.strOr("status", "draft"), returnRemarks = obj.str("return_remarks"),
        publicationVersion = obj.intOr("publication_version"),
        marks = obj.arr("marks").mapNotNull { it.asObj() }.map {
            MarkEntry(
                it.strOr("student_id"), it.strOr("display_name", "Student"), it.str("admission_no"),
                it.bool("entered"), it.str("state"), it.bool("absent"), it.bool("exempt"),
                it.double("marks_obtained"), it.double("max_marks"), it.double("percentage"),
            )
        },
        enteredCount = summary?.int("entered"), missingCount = summary?.int("missing"),
        totalStudents = summary?.int("total_students"),
    )
}

fun assessmentStatusLabel(status: String): String = when (status) {
    "draft" -> "Draft"; "submitted" -> "Submitted for review"
    "approved" -> "Approved"; "published" -> "Published"
    else -> status.replace('_', ' ').replaceFirstChar { it.uppercase() }
}

/** Marks display: whole numbers without decimals, absent/exempt never as 0. */
fun formatMarks(value: Double?): String = when {
    value == null -> "—"
    value == value.toLong().toDouble() -> value.toLong().toString()
    else -> "%.1f".format(value)
}

// --------------------------------------------------------------------- M5
// Fees, invoices, payments, receipts (docs/M5_API_CONTRACT.md).
// Money is integer paise (INR) from the API; formatting is display-only.
// Online payment is a disabled, labelled adapter — no fake checkout.

/** Exact disabled label from the API contract (fallback if server omits it). */
const val ONLINE_PAYMENT_DISABLED_LABEL =
    "Online payment not enabled — school to choose provider"

data class OnlinePaymentState(
    val enabled: Boolean,
    val status: String?,
    val label: String,
    val message: String?,
)

fun parseOnlinePayment(obj: Map<String, Any?>?): OnlinePaymentState? {
    if (obj == null) return null
    return OnlinePaymentState(
        enabled = obj.bool("enabled"),
        status = obj.str("status"),
        label = obj.str("label")?.takeIf { it.isNotBlank() } ?: ONLINE_PAYMENT_DISABLED_LABEL,
        message = obj.str("message"),
    )
}

/** Per-student dues summary (student dashboard, guardian child block, fees view). */
data class FeesSummary(
    val currency: String,
    val outstandingPaise: Long,
    val openInvoices: Int,
    val overdueCount: Int,
    val nextDueDate: String?,
    val nextDueAmountPaise: Long?,
    val nextDueInvoiceId: String?,
    val onlinePayment: OnlinePaymentState?,
)

fun parseFeesSummary(obj: Map<String, Any?>?): FeesSummary? {
    if (obj == null || !obj.containsKey("outstanding_paise")) return null
    return FeesSummary(
        currency = obj.strOr("currency", "INR"),
        outstandingPaise = obj.longOr("outstanding_paise"),
        openInvoices = obj.intOr("open_invoices"),
        overdueCount = obj.intOr("overdue_count"),
        nextDueDate = obj.str("next_due_date"),
        nextDueAmountPaise = obj.long("next_due_amount_paise"),
        nextDueInvoiceId = obj.str("next_due_invoice_id"),
        onlinePayment = parseOnlinePayment(obj.obj("online_payment")),
    )
}

/** School-wide finance summary (accounts / school_admin / principal). */
data class FinanceSummary(
    val currency: String,
    val collectionsTodayPaise: Long,
    val collectionsTodayCount: Int,
    val outstandingTotalPaise: Long,
    val openInvoices: Int,
    val overdueCount: Int,
    val invoicesByStatus: Map<String, Int>,
    val onlinePayment: OnlinePaymentState?,
)

fun parseFinanceSummary(obj: Map<String, Any?>?): FinanceSummary? {
    if (obj == null || !obj.containsKey("collections_today_paise")) return null
    return FinanceSummary(
        currency = obj.strOr("currency", "INR"),
        collectionsTodayPaise = obj.longOr("collections_today_paise"),
        collectionsTodayCount = obj.intOr("collections_today_count"),
        outstandingTotalPaise = obj.longOr("outstanding_total_paise"),
        openInvoices = obj.intOr("open_invoices"),
        overdueCount = obj.intOr("overdue_count"),
        invoicesByStatus = parseCountMap(obj.obj("invoices_by_status")),
        onlinePayment = parseOnlinePayment(obj.obj("online_payment")),
    )
}

data class InvoiceLine(
    val id: String,
    val kind: String, // fee | concession
    val label: String,
    val amountPaise: Long, // concession lines are negative
)

data class FeePayment(
    val id: String,
    val invoiceId: String,
    val studentId: String,
    val amountPaise: Long,
    val channel: String?, // manual | online
    val mode: String?, // cash | cheque | upi_office | bank_transfer | online
    val reference: String?,
    val status: String, // pending | recorded | reversed | failed
    val paidOn: String?,
    val receiptId: String?,
    val receiptNumber: String?,
    val reversalReason: String?,
) {
    val isVoid: Boolean get() = status == "reversed"
}

fun parseFeePayment(obj: Map<String, Any?>): FeePayment = FeePayment(
    id = obj.strOr("id"),
    invoiceId = obj.strOr("invoice_id"),
    studentId = obj.strOr("student_id"),
    amountPaise = obj.longOr("amount_paise"),
    channel = obj.str("channel"),
    mode = obj.str("mode"),
    reference = obj.str("reference"),
    status = obj.strOr("status", "recorded"),
    paidOn = obj.str("paid_on"),
    receiptId = obj.str("receipt_id"),
    receiptNumber = obj.str("receipt_number"),
    reversalReason = obj.str("reversal_reason"),
)

data class FeeInvoice(
    val id: String,
    val invoiceNumber: String,
    val studentId: String,
    val displayName: String,
    val admissionNo: String?,
    val grade: String?,
    val section: String?,
    val term: String?,
    val academicYear: String?,
    val dueDate: String?,
    val status: String, // unpaid | partially_paid | paid | waived | cancelled
    val isOverdue: Boolean,
    val subtotalPaise: Long,
    val concessionPaise: Long,
    val lateFeePaise: Long,
    val lateFeeEnabled: Boolean,
    val totalPaise: Long,
    val paidPaise: Long,
    val waivedPaise: Long,
    val balancePaise: Long,
    val isDemo: Boolean,
    val waiveReason: String?,
    val cancelReason: String?,
    val onlinePayment: OnlinePaymentState?,
    val canPay: Boolean?,
    val readOnly: Boolean?,
    val lines: List<InvoiceLine>,
    val payments: List<FeePayment>,
) {
    val classLabel: String
        get() = listOfNotNull(grade, section).joinToString("-").ifBlank { "Class not assigned" }
    val isOpen: Boolean get() = (status == "unpaid" || status == "partially_paid") && balancePaise > 0
}

fun parseFeeInvoice(obj: Map<String, Any?>): FeeInvoice = FeeInvoice(
    id = obj.strOr("id"),
    invoiceNumber = obj.strOr("invoice_number", "Invoice"),
    studentId = obj.strOr("student_id"),
    displayName = obj.strOr("display_name", "Student"),
    admissionNo = obj.str("admission_no"),
    grade = obj.str("grade"),
    section = obj.str("section"),
    term = obj.str("term"),
    academicYear = obj.str("academic_year"),
    dueDate = obj.str("due_date"),
    status = obj.strOr("status", "unpaid"),
    isOverdue = obj.bool("is_overdue"),
    subtotalPaise = obj.longOr("subtotal_paise"),
    concessionPaise = obj.longOr("concession_paise"),
    lateFeePaise = obj.longOr("late_fee_paise"),
    lateFeeEnabled = obj.bool("late_fee_enabled"),
    totalPaise = obj.longOr("total_paise"),
    paidPaise = obj.longOr("paid_paise"),
    waivedPaise = obj.longOr("waived_paise"),
    balancePaise = obj.longOr("balance_paise"),
    isDemo = obj.bool("is_demo"),
    waiveReason = obj.str("waive_reason"),
    cancelReason = obj.str("cancel_reason"),
    onlinePayment = parseOnlinePayment(obj.obj("online_payment")),
    canPay = obj["can_pay"] as? Boolean,
    readOnly = obj["read_only"] as? Boolean,
    lines = obj.arr("lines").mapNotNull { it.asObj() }.map {
        InvoiceLine(
            id = it.strOr("id"),
            kind = it.strOr("kind", "fee"),
            label = it.strOr("label", "Fee"),
            amountPaise = it.longOr("amount_paise"),
        )
    },
    payments = obj.arr("payments").mapNotNull { it.asObj() }.map(::parseFeePayment),
)

data class FeeReceipt(
    val id: String,
    val receiptNumber: String,
    val paymentId: String,
    val invoiceId: String,
    val invoiceNumber: String?,
    val studentId: String,
    val displayName: String,
    val admissionNo: String?,
    val academicYear: String?,
    val amountPaise: Long,
    val mode: String?,
    val reference: String?,
    val channel: String?,
    val paymentStatus: String?,
    val isVoid: Boolean,
    val paidOn: String?,
    val invoiceStatus: String?,
    val invoiceBalancePaise: Long?,
    val issuedAt: String?,
    val isDemo: Boolean,
)

fun parseFeeReceipt(obj: Map<String, Any?>): FeeReceipt = FeeReceipt(
    id = obj.strOr("id"),
    receiptNumber = obj.strOr("receipt_number", "Receipt"),
    paymentId = obj.strOr("payment_id"),
    invoiceId = obj.strOr("invoice_id"),
    invoiceNumber = obj.str("invoice_number"),
    studentId = obj.strOr("student_id"),
    displayName = obj.strOr("display_name", "Student"),
    admissionNo = obj.str("admission_no"),
    academicYear = obj.str("academic_year"),
    amountPaise = obj.longOr("amount_paise"),
    mode = obj.str("mode"),
    reference = obj.str("reference"),
    channel = obj.str("channel"),
    paymentStatus = obj.str("payment_status"),
    isVoid = obj.bool("is_void"),
    paidOn = obj.str("paid_on"),
    invoiceStatus = obj.str("invoice_status"),
    invoiceBalancePaise = obj.long("invoice_balance_paise"),
    issuedAt = obj.str("issued_at"),
    isDemo = obj.bool("is_demo"),
)

/** GET /v1/fees/me and GET /v1/fees/students/{id} payload. */
data class StudentFees(
    val studentId: String,
    val admissionNo: String?,
    val canPay: Boolean,
    val readOnly: Boolean,
    val summary: FeesSummary?,
    val invoices: List<FeeInvoice>,
    val payments: List<FeePayment>,
    val onlinePayment: OnlinePaymentState?,
) {
    /** Receipts are the payments that carry a receipt number (void ones stay readable). */
    val receipts: List<FeePayment> get() = payments.filter { !it.receiptNumber.isNullOrBlank() }
}

fun parseStudentFees(obj: Map<String, Any?>): StudentFees = StudentFees(
    studentId = obj.strOr("student_id"),
    admissionNo = obj.str("admission_no"),
    canPay = obj.bool("can_pay"),
    readOnly = obj.bool("read_only"),
    summary = parseFeesSummary(obj.obj("summary")),
    invoices = obj.arr("invoices").mapNotNull { it.asObj() }.map(::parseFeeInvoice),
    payments = obj.arr("payments").mapNotNull { it.asObj() }.map(::parseFeePayment),
    onlinePayment = parseOnlinePayment(obj.obj("online_payment")),
)

fun invoiceStatusLabel(status: String): String = when (status) {
    "unpaid" -> "Unpaid"
    "partially_paid" -> "Partially paid"
    "paid" -> "Paid"
    "waived" -> "Waived"
    "cancelled" -> "Cancelled"
    else -> status.replace('_', ' ').replaceFirstChar { it.uppercase() }
}

fun paymentModeLabel(mode: String?): String = when (mode) {
    "cash" -> "Cash (school office)"
    "cheque" -> "Cheque"
    "upi_office" -> "UPI at school office"
    "bank_transfer" -> "Bank transfer"
    "online" -> "Online"
    null, "" -> "—"
    else -> mode.replace('_', ' ').replaceFirstChar { it.uppercase() }
}

fun paymentStatusLabel(status: String): String = when (status) {
    "recorded" -> "Recorded"
    "reversed" -> "Reversed (void)"
    "pending" -> "Pending"
    "failed" -> "Failed"
    else -> status.replace('_', ' ').replaceFirstChar { it.uppercase() }
}

/**
 * Pay-button state, honestly disabled in every case (no gateway exists yet).
 * Returns the disabled button label, or null when no Pay button may be shown
 * at all (student read-only STU-07, staff, teacher). Never enables checkout.
 */
fun payButtonLabel(
    role: String?,
    canPay: Boolean,
    onlineLabel: String?,
    balancePaise: Long,
): String? = when {
    role != "guardian" -> null
    balancePaise <= 0L -> "No balance due on this invoice"
    !canPay -> "Not authorised to pay — contact the school office"
    else -> onlineLabel?.takeIf { it.isNotBlank() } ?: ONLINE_PAYMENT_DISABLED_LABEL
}

/**
 * Integer paise -> INR with Indian digit grouping (lakh/crore style):
 * 1600000 -> "₹16,000", 10000000 -> "₹1,00,000", 123456789 -> "₹12,34,567.89",
 * -200000 -> "-₹2,000", 50 -> "₹0.50". Display only; never rounds.
 */
fun formatPaiseINR(paise: Long): String {
    val negative = paise < 0
    val abs = if (negative) -paise else paise
    val rupees = (abs / 100).toString()
    val remainder = (abs % 100).toInt()
    val grouped = if (rupees.length <= 3) {
        rupees
    } else {
        val head = rupees.dropLast(3)
        val tail = rupees.takeLast(3)
        val pairs = mutableListOf<String>()
        var rest = head
        while (rest.length > 2) {
            pairs.add(0, rest.takeLast(2))
            rest = rest.dropLast(2)
        }
        pairs.add(0, rest)
        pairs.joinToString(",") + "," + tail
    }
    val fraction = if (remainder == 0) "" else ".%02d".format(remainder)
    return (if (negative) "-₹" else "₹") + grouped + fraction
}

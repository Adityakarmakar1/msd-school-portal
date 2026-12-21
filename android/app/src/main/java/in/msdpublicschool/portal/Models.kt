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
    "student" -> "Attendance, timetable, notices and calendar"
    "guardian" -> "Your linked children's attendance, notices and calendar"
    "teacher" -> "Assigned classes, attendance-taking, notices and calendar"
    "school_admin" -> "School overview, attendance status and notices"
    "principal" -> "Read-only school overview"
    "accounts" -> "Read-only overview (fees arrive in M5)"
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
)

fun parseDashboard(obj: Map<String, Any?>): Dashboard {
    val notices = obj.obj("notices")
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

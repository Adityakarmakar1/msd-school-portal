package `in`.msdpublicschool.portal

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

/**
 * JSON + model parsing against fixture payloads in the exact M2/M3 contract
 * shapes (trimmed from live seeded-backend responses, synthetic data).
 */
class ApiParsingTest {

    @Test
    fun `json parser handles nested values escapes and numbers`() {
        val obj = Json.parseObject(
            """{"a":1,"b":[true,null,"x\ny \"q\" ₹"],"c":{"d":-2.5e2},"e":"A"}""",
        )
        assertEquals(1, obj.int("a"))
        assertEquals(listOf(true, null, "x\ny \"q\" ₹"), obj.arr("b"))
        assertEquals(-250.0, obj.obj("c")!!.double("d")!!, 0.001)
        assertEquals("A", obj.str("e"))
    }

    @Test
    fun `json round trip preserves login payload`() {
        val payload = mapOf(
            "identifier" to "student@demo.msd",
            "password" to "Demo@12345",
            "marks" to listOf(mapOf("student_id" to "s1", "status" to "present")),
            "mark_all_present" to false,
            "note" to null,
        )
        val parsed = Json.parseObject(Json.stringify(payload))
        assertEquals("student@demo.msd", parsed.str("identifier"))
        assertEquals(false, parsed.bool("mark_all_present"))
        assertNull(parsed["note"])
        assertEquals("present", parsed.arr("marks")[0].asObj()!!.str("status"))
    }

    @Test
    fun `json parser rejects garbage`() {
        for (bad in listOf("", "{", """{"a":}""", "[1,]", "tru", """{"a":1} extra""")) {
            try {
                Json.parse(bad)
                fail("Expected parse failure for: $bad")
            } catch (expected: IllegalArgumentException) {
                // expected
            }
        }
    }

    @Test
    fun `student dashboard parses attendance timetable notices events`() {
        val dashboard = parseDashboard(
            Json.parseObject(
                """
                {"role":"student","date":"2026-12-21","unread_notifications":0,
                 "unread_notices":3,
                 "latest_notices":[{"id":"n1","title":"Welcome","body":"Hi","category":"general",
                   "audience_label":"Whole school","pinned":true,"requires_ack":false,
                   "author":"Demo Admin","published_at":"2026-12-20T15:39:50+00:00",
                   "is_read":false,"acknowledged_at":null,"is_expired":false}],
                 "upcoming_events":[{"id":"e1","title":"Assembly","category":"event",
                   "starts_at":"2026-12-24T03:30:00+00:00","ends_at":"2026-12-24T04:30:00+00:00",
                   "all_day":false,"location":"Assembly hall","audience_label":"Whole school"}],
                 "student":{"student_id":"s1","display_name":"Aarav Verma","admission_no":"MSD1001",
                   "section_id":"sec1","section":"A","grade":"VIII",
                   "attendance":{"present":8,"absent":1,"late":0,"leave":1,"total":10,
                     "denominator":10,"percentage":80.0},
                   "today_timetable":[{"id":"p1","section":"A","grade":"VIII","subject":"Mathematics",
                     "teacher":"Demo Teacher","period_no":1,"start_time":"08:00","end_time":"08:45",
                     "room":"R-201"}]},
                 "attendance":{"present":8,"absent":1,"late":0,"leave":1,"total":10,"percentage":80.0},
                 "today_timetable":[]}
                """.trimIndent(),
            ),
        )
        assertEquals("student", dashboard.role)
        assertEquals(3, dashboard.unreadNotices)
        assertEquals("Aarav Verma", dashboard.student!!.displayName)
        assertEquals("VIII-A", dashboard.student!!.classLabel)
        assertEquals(80.0, dashboard.student!!.attendance!!.percentage!!, 0.001)
        assertEquals("Mathematics", dashboard.student!!.todayTimetable[0].subject)
        assertTrue(dashboard.latestNotices[0].pinned)
        assertEquals("Assembly", dashboard.upcomingEvents[0].title)
    }

    @Test
    fun `null percentage stays null and formats as no data`() {
        val summary = parseAttendanceSummary(
            Json.parseObject(
                """{"present":0,"absent":0,"late":0,"leave":0,"total":0,"percentage":null}""",
            ),
        )
        assertNull(summary!!.percentage)
        assertEquals("No data yet", formatPercent(null))
        assertEquals("80%", formatPercent(80.0))
        assertEquals("83.3%", formatPercent(83.333))
    }

    @Test
    fun `guardian dashboard children parse with relationship`() {
        val dashboard = parseDashboard(
            Json.parseObject(
                """
                {"role":"guardian","date":"2026-12-21","unread_notifications":1,"unread_notices":4,
                 "latest_notices":[],"upcoming_events":[],
                 "children":[
                   {"student_id":"s1","display_name":"Aarav Verma","admission_no":"MSD1001",
                    "section":"A","grade":"VIII","relationship":"father",
                    "attendance":{"present":8,"absent":1,"late":0,"leave":1,"total":10,"percentage":80.0},
                    "today_timetable":[]},
                   {"student_id":"s2","display_name":"Vihaan Verma","admission_no":"MSD1009",
                    "section":"B","grade":"V","relationship":"father",
                    "attendance":{"present":9,"absent":0,"late":1,"leave":0,"total":10,"percentage":100.0},
                    "today_timetable":[]}]}
                """.trimIndent(),
            ),
        )
        assertEquals(2, dashboard.children.size)
        assertEquals("V-B", dashboard.children[1].classLabel)
        assertEquals("father", dashboard.children[0].relationship)
    }

    @Test
    fun `teacher dashboard pending and assigned sections parse`() {
        val dashboard = parseDashboard(
            Json.parseObject(
                """
                {"role":"teacher","date":"2026-12-21","unread_notifications":0,"unread_notices":3,
                 "latest_notices":[],"upcoming_events":[],
                 "assigned_sections":[{"section_id":"sec1","section":"A","grade":"VIII",
                   "subjects":["Mathematics"],"is_class_teacher":true,"student_count":4,
                   "attendance_today":{"section_id":"sec1","section":"A","grade":"VIII",
                     "date":"2026-12-21","session_id":"sess1","status":"draft",
                     "counts":{"present":0,"absent":0,"late":0,"leave":0,"marked":0,
                       "unmarked":4,"total":4}}}],
                 "pending_attendance":[{"section_id":"sec1","section":"A","grade":"VIII",
                   "date":"2026-12-21","session_id":"sess1","status":"draft",
                   "counts":{"present":0,"absent":0,"late":0,"leave":0,"marked":0,
                     "unmarked":4,"total":4}}],
                 "today_timetable":[]}
                """.trimIndent(),
            ),
        )
        assertEquals(1, dashboard.pendingAttendance.size)
        assertEquals("draft", dashboard.pendingAttendance[0].status)
        assertEquals(4, dashboard.pendingAttendance[0].unmarked)
        assertTrue(dashboard.assignedSections[0].isClassTeacher)
    }

    @Test
    fun `register session roster parses unmarked as null`() {
        val session = parseRegisterSession(
            Json.parseObject(
                """
                {"id":"sess1","section_id":"sec1","section":"A","grade":"VIII",
                 "date":"2026-12-21","status":"draft","submitted_at":null,
                 "counts":{"present":1,"absent":0,"late":0,"leave":0,"marked":1,"unmarked":1,"total":2},
                 "roster":[
                   {"student_id":"s1","display_name":"Aarav Verma","admission_no":"MSD1001",
                    "status":"present","note":null},
                   {"student_id":"s2","display_name":"Meera Nair","admission_no":"MSD1002",
                    "status":null,"note":null}]}
                """.trimIndent(),
            ),
        )
        assertTrue(session.isEditable)
        assertEquals("present", session.roster[0].status)
        assertNull(session.roster[1].status)
    }

    @Test
    fun `error envelope unmarked ids are extracted`() {
        val error = Json.parseObject(
            """{"error":{"code":"validation_error","message":"Unmarked students remain.",
               "field_errors":{"unmarked_student_ids":["s2","s3"]},
               "request_id":"r1","retryable":false}}""",
        ).obj("error")!!
        val exception = ApiException(
            422, error.strOr("code"), error.strOr("message"),
            error.obj("field_errors") ?: emptyMap(),
        )
        assertEquals(listOf("s2", "s3"), exception.unmarkedStudentIds)
    }

    @Test
    fun `base url normalisation`() {
        assertEquals("http://10.0.2.2:8000", SessionStore.normaliseBaseUrl("http://10.0.2.2:8000/"))
        assertEquals("http://192.168.1.10:8000", SessionStore.normaliseBaseUrl("192.168.1.10:8000"))
        assertEquals(SessionStore.DEFAULT_BASE_URL, SessionStore.normaliseBaseUrl("  "))
        assertEquals("https://portal.example.edu", SessionStore.normaliseBaseUrl("https://portal.example.edu/"))
    }

    @Test
    fun `role labels map guardian to parent`() {
        assertEquals("Parent", roleLabel("guardian"))
        assertEquals("School Admin", roleLabel("school_admin"))
        assertEquals("Teacher", roleLabel("teacher"))
    }

    @Test
    fun `m4 student dashboard homework and latest result parse`() {
        val dashboard = parseDashboard(
            Json.parseObject(
                """
                {"role":"student","date":"2026-12-21","unread_notifications":0,"unread_notices":0,
                 "student":{"student_id":"s1","display_name":"Aarav Verma","admission_no":"MSD1001",
                   "section_id":"sec1","section":"A","grade":"VIII","attendance":null,"today_timetable":[],
                   "homework":{"pending":2,"overdue":1,"done":1,"total":3},
                   "latest_result":{"term_id":"t2","term":"Term 2","overall_percentage":82.4,
                     "overall_grade":"A","grade_bands_are_demo":true,"published_assessments":3}},
                 "homework":{"pending":2,"overdue":1,"done":1,"total":3},
                 "homework_pending":2,
                 "latest_result":{"term_id":"t2","term":"Term 2","overall_percentage":82.4,
                   "overall_grade":"A","grade_bands_are_demo":true,"published_assessments":3}}
                """.trimIndent(),
            ),
        )
        assertEquals(2, dashboard.homework!!.pending)
        assertEquals(1, dashboard.homework!!.overdue)
        assertEquals(82.4, dashboard.latestResult!!.overallPercentage!!, 0.001)
        assertEquals("A", dashboard.latestResult!!.overallGrade)
        assertTrue(dashboard.latestResult!!.gradeBandsAreDemo)
        assertEquals(2, dashboard.student!!.homework!!.pending)
    }

    @Test
    fun `m4 teacher and admin dashboard queues parse`() {
        val teacher = parseDashboard(
            Json.parseObject(
                """{"role":"teacher","homework_summary":{"published":4,"drafts":1,"archived":0,
                    "expected_submissions":40,"done_submissions":12,"pending_submissions":28,
                    "overdue_items":1},
                   "assessments":{"draft":1,"submitted":1,"approved":0,"published":3}}""",
            ),
        )
        assertEquals(28, teacher.teacherHomework!!.pendingSubmissions)
        assertEquals(1, teacher.assessmentCounts["submitted"])
        val admin = parseDashboard(
            Json.parseObject(
                """{"role":"school_admin","homework":{"draft":1,"published":5,"archived":0},
                   "assessments":{"draft":1,"submitted":1,"approved":1,"published":5},
                   "assessments_awaiting_approval":1,"assessments_awaiting_publication":1}""",
            ),
        )
        assertEquals(5, admin.homeworkCounts["published"])
        assertEquals(1, admin.assessmentsAwaitingApproval)
        assertNull(admin.homework) // admin shape has no per-student pending counts
    }

    @Test
    fun `homework display states derive from server status`() {
        fun hw(statusJson: String) = parseHomework(
            Json.parseObject(
                """{"id":"h1","section_id":"sec1","section":"A","grade":"VIII","subject_id":"sub1",
                   "subject":"Mathematics","teacher":"Demo Teacher","title":"Ex 4.2",
                   "description":"Q1-10","due_date":"2026-12-20","is_overdue":false,
                   "submission_type":"text","status":"published",
                   "attachments_status":"disabled_no_storage","student_status":$statusJson}""",
            ),
        )
        assertEquals(
            "overdue",
            hw("""{"status":"pending","is_overdue":true,"is_late":false,"submission_text":null,
                   "submission_version":0,"submitted_at":null,"done_at":null}""").displayState,
        )
        val doneLate = hw(
            """{"status":"done","is_overdue":false,"is_late":true,"submission_text":"42",
               "submission_version":2,"submitted_at":"2026-12-21T10:00:00+00:00",
               "done_at":"2026-12-21T10:00:00+00:00"}""",
        )
        assertEquals("done_late", doneLate.displayState)
        assertEquals(2, doneLate.studentStatus!!.submissionVersion)
        assertEquals("Done (late)", homeworkStateLabel(doneLate.displayState))
    }

    @Test
    fun `report card parses subjects totals rank and demo bands`() {
        val report = parseReportCard(
            Json.parseObject(
                """
                {"student_id":"s1","display_name":"Aarav Verma","admission_no":"MSD1001",
                 "grade":"VIII","section":"A",
                 "term":{"id":"t2","name":"Term 2","academic_year":"2026-27",
                   "starts_on":"2026-10-01","ends_on":"2027-03-31"},
                 "subjects":[{"subject_id":"sub1","subject":"Mathematics","assessments":[],
                   "marks_obtained":41,"max_marks":50,"percentage":82.0,"grade":"A",
                   "absent_count":1,"exempt_count":0},
                  {"subject_id":"sub2","subject":"Science","assessments":[],
                   "marks_obtained":null,"max_marks":null,"percentage":null,"grade":null,
                   "absent_count":1,"exempt_count":0}],
                 "total_marks_obtained":103,"total_max_marks":125,"overall_percentage":82.4,
                 "overall_grade":"A","grade_bands_are_demo":true,
                 "grade_bands_note":"Demo bands","attendance_percentage":80.0,
                 "rank":null,"rank_status":"unavailable_policy_not_confirmed",
                 "published_assessments":3}
                """.trimIndent(),
            ),
        )
        assertEquals("Term 2", report.termName)
        assertEquals(82.4, report.overallPercentage!!, 0.001)
        assertNull(report.subjects[1].percentage) // absent-only subject never 0
        assertEquals("unavailable_policy_not_confirmed", report.rankStatus)
        assertTrue(report.gradeBandsAreDemo)
    }

    @Test
    fun `assessment roster keeps absent distinct from scored zero`() {
        val assessment = parseAssessment(
            Json.parseObject(
                """
                {"id":"a1","section_id":"sec1","section":"A","grade":"VIII","subject_id":"sub1",
                 "subject":"Mathematics","term":{"id":"t2","name":"Term 2"},
                 "assessment_type":"Unit Test","title":"UT3","max_marks":25,
                 "assessment_date":"2026-12-21","status":"draft","return_remarks":null,
                 "publication_version":0,
                 "marks":[
                   {"student_id":"s1","display_name":"Aarav","admission_no":"MSD1001","entered":true,
                    "state":"present","absent":false,"exempt":false,"marks_obtained":0,
                    "max_marks":25,"percentage":0.0},
                   {"student_id":"s2","display_name":"Meera","admission_no":"MSD1002","entered":true,
                    "state":"absent","absent":true,"exempt":false,"marks_obtained":null,
                    "max_marks":25,"percentage":null},
                   {"student_id":"s3","display_name":"Kabir","admission_no":"MSD1003","entered":false,
                    "state":null,"absent":false,"exempt":false,"marks_obtained":null,
                    "max_marks":25,"percentage":null}],
                 "entry_summary":{"total_students":3,"entered":2,"missing":1,"absent":1,"exempt":0}}
                """.trimIndent(),
            ),
        )
        assertTrue(assessment.isEditable)
        assertEquals(0.0, assessment.marks[0].marksObtained!!, 0.001)
        assertNull(assessment.marks[1].marksObtained)
        assertTrue(assessment.marks[1].absent)
        assertEquals(1, assessment.missingCount)
        assertEquals("25", formatMarks(25.0))
        assertEquals("—", formatMarks(null))
    }

    @Test
    fun `missing marks ids are extracted from error envelope`() {
        val exception = ApiException(
            422, "validation_error", "Missing marks.",
            mapOf("missing_student_ids" to listOf("s3")),
        )
        assertEquals(listOf("s3"), exception.missingStudentIds)
    }
}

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
}

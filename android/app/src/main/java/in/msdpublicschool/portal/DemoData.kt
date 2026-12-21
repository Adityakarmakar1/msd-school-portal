package `in`.msdpublicschool.portal

/**
 * SYNTHETIC DEMO DATA ONLY.
 * Every person, class, amount and date in this file is fictional, invented for
 * showing the school a demo slice. Nothing here comes from the reference
 * collages or from any real school record. Consistency (attendance %,
 * fee totals, result %) is derived, not hardcoded, and unit-tested.
 */

data class FeeItem(val name: String, val amountRupees: Int, val paid: Boolean)

data class HomeworkItem(
    val subject: String,
    val title: String,
    val dueLabel: String,
    val status: String, // Pending / Submitted / Completed
)

data class SubjectMark(val subject: String, val marks: Int, val maxMarks: Int, val grade: String)

data class ChildProfile(
    val name: String,
    val classSection: String,
    val admissionId: String,
    val presentDays: Int,
    val absentDays: Int,
    val leaveDays: Int,
    val eligibleDays: Int,
    val feeItems: List<FeeItem>,
    val homework: List<HomeworkItem>,
    val subjects: List<SubjectMark>,
    val examName: String,
    val overallGrade: String,
) {
    val attendancePercent: Int
        get() = if (eligibleDays == 0) 0 else Math.round(presentDays * 100f / eligibleDays)
    val pendingHomework: Int get() = homework.count { it.status == "Pending" }
    val totalBilledRupees: Int get() = feeItems.sumOf { it.amountRupees }
    val totalPaidRupees: Int get() = feeItems.filter { it.paid }.sumOf { it.amountRupees }
    val totalDueRupees: Int get() = totalBilledRupees - totalPaidRupees
    val resultPercent: Double
        get() {
            val max = subjects.sumOf { it.maxMarks }
            return if (max == 0) 0.0 else subjects.sumOf { it.marks } * 100.0 / max
        }
}

data class Notice(val title: String, val meta: String, val category: String, val isNew: Boolean = false)

data class Period(
    val label: String,
    val time: String,
    val subject: String,
    val detail: String, // teacher or class/room
)

data class TeacherClass(
    val classSection: String,
    val subject: String,
    val students: Int,
    val attendanceStatus: String, // Submitted / Pending
)

object DemoData {
    const val schoolName = "MSD Public School"
    const val schoolPlace = "Sidki, Saharanpur"
    const val schoolRegion = "Uttar Pradesh"
    const val termLabel = "Term II · 2026–27 (demo)"

    val kabir = ChildProfile(
        name = "Kabir Malhotra",
        classSection = "Class VIII – A",
        admissionId = "DEMO-1042",
        presentDays = 24, absentDays = 1, leaveDays = 0, eligibleDays = 25,
        feeItems = listOf(
            FeeItem("Tuition Fee", 16_500, paid = false),
            FeeItem("Transport Fee", 3_600, paid = false),
            FeeItem("Activity Fee", 2_200, paid = true),
            FeeItem("Examination Fee", 1_200, paid = true),
        ),
        homework = listOf(
            HomeworkItem("Mathematics", "Algebra worksheet — Q1 to Q10", "Due tomorrow", "Pending"),
            HomeworkItem("Science", "Diagram: parts of a plant cell", "Due Friday", "Pending"),
            HomeworkItem("English", "Essay: My favourite season", "Due Monday", "Pending"),
            HomeworkItem("Social Science", "Map work — rivers of India", "Submitted yesterday", "Submitted"),
        ),
        subjects = listOf(
            SubjectMark("Mathematics", 92, 100, "A"),
            SubjectMark("Science", 88, 100, "A"),
            SubjectMark("English", 86, 100, "A"),
            SubjectMark("Social Science", 90, 100, "A"),
            SubjectMark("Computer", 92, 100, "A"),
        ),
        examName = "Half-Yearly Examination (demo)",
        overallGrade = "A",
    )

    val ira = ChildProfile(
        name = "Ira Malhotra",
        classSection = "Class V – B",
        admissionId = "DEMO-1187",
        presentDays = 22, absentDays = 2, leaveDays = 1, eligibleDays = 25,
        feeItems = listOf(
            FeeItem("Tuition Fee", 14_200, paid = false),
            FeeItem("Transport Fee", 3_600, paid = false),
            FeeItem("Activity Fee", 1_800, paid = true),
            FeeItem("Examination Fee", 1_000, paid = true),
        ),
        homework = listOf(
            HomeworkItem("Hindi", "Reading practice — Chapter 6", "Due tomorrow", "Pending"),
            HomeworkItem("Mathematics", "Tables 12–15 revision", "Due Thursday", "Pending"),
            HomeworkItem("English", "Word meanings — Unit 4", "Completed", "Completed"),
        ),
        subjects = listOf(
            SubjectMark("Mathematics", 94, 100, "A+"),
            SubjectMark("Science", 90, 100, "A"),
            SubjectMark("English", 92, 100, "A"),
            SubjectMark("Hindi", 89, 100, "A"),
            SubjectMark("Computer", 91, 100, "A"),
        ),
        examName = "Half-Yearly Examination (demo)",
        overallGrade = "A",
    )

    /** The signed-in student in the demo is Kabir; the parent is linked to both children. */
    val student = kabir
    val parentName = "Rohan Malhotra"
    val parentChildren = listOf(kabir, ira)

    val teacherName = "Ms Sana Qureshi"
    val teacherSubject = "Mathematics"
    val teacherId = "DEMO-T-031"
    val teacherClasses = listOf(
        TeacherClass("VIII – A", "Mathematics", 38, "Pending"),
        TeacherClass("VIII – B", "Mathematics", 36, "Pending"),
        TeacherClass("IX – A", "Mathematics", 40, "Submitted"),
    )
    val teacherNextLesson = "VIII – A · Mathematics · Room 12"
    val teacherGradingPending = 14

    val notices = listOf(
        Notice("Winter break schedule", "School office · For all classes", "Circular", isNew = true),
        Notice("Annual function rehearsals", "Activities team · Classes VI–XII", "Events"),
        Notice("Parent–teacher meeting — Term II", "School office · Bookings open in full app", "Academic"),
        Notice("Change in bus timing (Route 4)", "Transport desk · From next Monday", "Transport"),
    )

    val studentTimetable = listOf(
        Period("Period 1", "08:00 – 08:45", "Mathematics", "Ms Sana Qureshi · Room 12"),
        Period("Period 2", "08:50 – 09:35", "Science", "Mr Devendra Pal · Lab 1"),
        Period("Period 3", "09:50 – 10:35", "English", "Ms Ritu Chauhan · Room 12"),
        Period("Period 4", "10:40 – 11:25", "Social Science", "Mr Imran Sheikh · Room 12"),
        Period("Period 5", "11:45 – 12:30", "Computer", "Ms Neha Gupta · Computer Lab"),
    )

    val teacherTimetable = listOf(
        Period("P1", "08:00 – 08:45", "Mathematics", "VIII – A · Room 12"),
        Period("P2", "08:50 – 09:35", "Mathematics", "IX – A · Room 9"),
        Period("P3", "09:50 – 10:35", "Mathematics", "VIII – B · Room 14"),
        Period("P5", "11:45 – 12:30", "Practice / Doubts", "VIII – A · Room 12"),
    )
}

/** Indian-format rupee label for demo amounts, e.g. ₹20,100. */
fun rupees(amount: Int): String {
    val s = amount.toString()
    if (s.length <= 3) return "₹$s"
    val last3 = s.takeLast(3)
    var rest = s.dropLast(3)
    val parts = mutableListOf<String>()
    while (rest.length > 2) {
        parts.add(0, rest.takeLast(2))
        rest = rest.dropLast(2)
    }
    if (rest.isNotEmpty()) parts.add(0, rest)
    return "₹" + (parts + last3).joinToString(",")
}

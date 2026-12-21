package `in`.msdpublicschool.portal

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** Synthetic demo data must be internally consistent — the school will check the maths. */
class DemoDataTest {

    @Test
    fun `attendance percent matches day counts`() {
        for (child in DemoData.parentChildren) {
            val expected = Math.round(child.presentDays * 100f / child.eligibleDays)
            assertEquals(expected, child.attendancePercent)
            assertTrue(child.presentDays + child.absentDays + child.leaveDays <= child.eligibleDays)
        }
        assertEquals(96, DemoData.kabir.attendancePercent)
        assertEquals(88, DemoData.ira.attendancePercent)
    }

    @Test
    fun `fee totals match line items`() {
        for (child in DemoData.parentChildren) {
            assertEquals(child.feeItems.sumOf { it.amountRupees }, child.totalBilledRupees)
            assertEquals(
                child.feeItems.filter { it.paid }.sumOf { it.amountRupees },
                child.totalPaidRupees,
            )
            assertEquals(child.totalBilledRupees - child.totalPaidRupees, child.totalDueRupees)
        }
        assertEquals(20_100, DemoData.kabir.totalDueRupees)
        assertEquals(17_800, DemoData.ira.totalDueRupees)
    }

    @Test
    fun `result percent matches subject marks`() {
        assertEquals(89.6, DemoData.kabir.resultPercent, 0.001)
        assertEquals(91.2, DemoData.ira.resultPercent, 0.001)
    }

    @Test
    fun `pending homework counts match list`() {
        assertEquals(3, DemoData.kabir.pendingHomework)
        assertEquals(2, DemoData.ira.pendingHomework)
    }

    @Test
    fun `rupee formatting uses Indian grouping`() {
        assertEquals("₹20,100", rupees(20_100))
        assertEquals("₹17,800", rupees(17_800))
        assertEquals("₹1,200", rupees(1_200))
        assertEquals("₹500", rupees(500))
    }
}

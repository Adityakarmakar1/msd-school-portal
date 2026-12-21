package `in`.msdpublicschool.portal

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * M5 fees parsing/formatting against fixture payloads in the exact
 * docs/M5_API_CONTRACT.md shapes (synthetic demo values). Money is integer
 * paise; online payment is a disabled, labelled adapter.
 */
class FeesParsingTest {

    private val onlineDisabled =
        """{"enabled":false,"status":"disabled",""" +
            """"label":"Online payment not enabled — school to choose provider",""" +
            """"message":"The school has not chosen a payment provider yet.",""" +
            """"checkout_url":null,"provider":null}"""

    @Test
    fun `paise formats as INR with Indian grouping and no rounding`() {
        assertEquals("₹0", formatPaiseINR(0))
        assertEquals("₹0.50", formatPaiseINR(50))
        assertEquals("₹1", formatPaiseINR(100))
        assertEquals("₹999", formatPaiseINR(99_900))
        assertEquals("₹1,000", formatPaiseINR(100_000))
        assertEquals("₹16,000", formatPaiseINR(1_600_000))
        assertEquals("₹26,000", formatPaiseINR(2_600_000))
        assertEquals("₹1,00,000", formatPaiseINR(10_000_000))
        assertEquals("₹2,30,000", formatPaiseINR(23_000_000))
        assertEquals("₹12,34,567.89", formatPaiseINR(123_456_789))
        assertEquals("₹1,00,00,000", formatPaiseINR(1_000_000_000))
        assertEquals("-₹2,000", formatPaiseINR(-200_000))
        assertEquals("-₹0.05", formatPaiseINR(-5))
    }

    @Test
    fun `student dashboard dues parse and stay read-only`() {
        val dashboard = parseDashboard(
            Json.parseObject(
                """
                {"role":"student","date":"2026-12-21","unread_notifications":0,
                 "unread_notices":0,"latest_notices":[],"upcoming_events":[],
                 "student":{"student_id":"s1","display_name":"Aarav Verma",
                   "admission_no":"MSD1001","section":"A","grade":"VIII",
                   "attendance":{"present":8,"absent":1,"late":0,"leave":1,"total":10,"percentage":80.0},
                   "today_timetable":[],
                   "fees":{"currency":"INR","outstanding_paise":1600000,"open_invoices":1,
                     "overdue_count":0,"next_due_date":"2027-01-04",
                     "next_due_amount_paise":1600000,"next_due_invoice_id":"inv1",
                     "online_payment":$onlineDisabled}},
                 "fees":{"currency":"INR","outstanding_paise":1600000,"open_invoices":1,
                   "overdue_count":0,"next_due_date":"2027-01-04",
                   "next_due_amount_paise":1600000,"next_due_invoice_id":"inv1",
                   "online_payment":$onlineDisabled}}
                """.trimIndent(),
            ),
        )
        assertEquals(1_600_000L, dashboard.fees!!.outstandingPaise)
        assertEquals("₹16,000", formatPaiseINR(dashboard.fees!!.outstandingPaise))
        assertEquals(1_600_000L, dashboard.student!!.fees!!.nextDueAmountPaise)
        assertFalse(dashboard.fees!!.onlinePayment!!.enabled)
        assertEquals(
            "Online payment not enabled — school to choose provider",
            dashboard.fees!!.onlinePayment!!.label,
        )
        assertNull(dashboard.finance)
        // Student never gets a Pay button (STU-07), whatever can_pay says.
        assertNull(payButtonLabel("student", canPay = true, onlineLabel = null, 1_600_000))
        assertNull(payButtonLabel("student", canPay = false, onlineLabel = null, 1_600_000))
    }

    @Test
    fun `guardian dashboard dues are per child with can_pay`() {
        val dashboard = parseDashboard(
            Json.parseObject(
                """
                {"role":"guardian","date":"2026-12-21","unread_notifications":0,
                 "unread_notices":0,"latest_notices":[],"upcoming_events":[],
                 "children":[
                   {"student_id":"s1","display_name":"Aarav Verma","admission_no":"MSD1001",
                    "section":"A","grade":"VIII","relationship":"father",
                    "can_pay":true,"can_pickup":true,"today_timetable":[],
                    "fees":{"currency":"INR","outstanding_paise":1600000,"open_invoices":1,
                      "overdue_count":1,"next_due_date":"2026-12-14",
                      "next_due_amount_paise":1600000,"next_due_invoice_id":"inv1",
                      "online_payment":$onlineDisabled}},
                   {"student_id":"s2","display_name":"Vihaan Verma","admission_no":"MSD1009",
                    "section":"B","grade":"V","relationship":"father",
                    "can_pay":false,"can_pickup":true,"today_timetable":[],
                    "fees":{"currency":"INR","outstanding_paise":2150000,"open_invoices":1,
                      "overdue_count":0,"next_due_date":"2027-01-04",
                      "next_due_amount_paise":2150000,"next_due_invoice_id":"inv2",
                      "online_payment":$onlineDisabled}}]}
                """.trimIndent(),
            ),
        )
        val (first, second) = dashboard.children
        assertEquals(true, first.canPay)
        assertEquals(1, first.fees!!.overdueCount)
        assertEquals(false, second.canPay)
        assertEquals(2_150_000L, second.fees!!.outstandingPaise)
        assertEquals(0, second.fees!!.overdueCount)
        assertNull(dashboard.fees)
        assertNull(dashboard.finance)
    }

    @Test
    fun `accounts and principal dashboard finance summary parses`() {
        fun staffDashboard(role: String, readOnly: Boolean) = parseDashboard(
            Json.parseObject(
                """
                {"role":"$role","date":"2026-12-21","unread_notifications":0,
                 "unread_notices":0,"latest_notices":[],"upcoming_events":[],
                 "read_only":$readOnly,"students":12,"sections":3,
                 "fees":{"currency":"INR","collections_today_paise":1000000,
                   "collections_today_count":1,"outstanding_total_paise":23000000,
                   "open_invoices":10,"overdue_count":2,
                   "invoices_by_status":{"unpaid":8,"partially_paid":2,"paid":2,
                     "waived":0,"cancelled":0},
                   "online_payment":$onlineDisabled}}
                """.trimIndent(),
            ),
        )
        val accounts = staffDashboard("accounts", readOnly = false)
        assertFalse(accounts.readOnly)
        assertEquals(1_000_000L, accounts.finance!!.collectionsTodayPaise)
        assertEquals("₹10,000", formatPaiseINR(accounts.finance!!.collectionsTodayPaise))
        assertEquals(23_000_000L, accounts.finance!!.outstandingTotalPaise)
        assertEquals("₹2,30,000", formatPaiseINR(accounts.finance!!.outstandingTotalPaise))
        assertEquals(2, accounts.finance!!.overdueCount)
        assertEquals(8, accounts.finance!!.invoicesByStatus["unpaid"])
        assertNull(accounts.fees)

        val principal = staffDashboard("principal", readOnly = true)
        assertTrue(principal.readOnly)
        assertEquals(23_000_000L, principal.finance!!.outstandingTotalPaise)
        // Staff never get a guardian Pay button in the app.
        assertNull(payButtonLabel("accounts", canPay = true, onlineLabel = null, 100_000))
        assertNull(payButtonLabel("principal", canPay = true, onlineLabel = null, 100_000))
        assertNull(payButtonLabel("school_admin", canPay = true, onlineLabel = null, 100_000))
    }

    @Test
    fun `teacher dashboard has no fee keys`() {
        val dashboard = parseDashboard(
            Json.parseObject(
                """
                {"role":"teacher","date":"2026-12-21","unread_notifications":0,
                 "unread_notices":0,"latest_notices":[],"upcoming_events":[],
                 "assigned_sections":[],"pending_attendance":[],"today_timetable":[]}
                """.trimIndent(),
            ),
        )
        assertNull(dashboard.fees)
        assertNull(dashboard.finance)
        assertNull(payButtonLabel("teacher", canPay = true, onlineLabel = null, 100_000))
    }

    @Test
    fun `student fees view parses invoices lines concessions payments receipts`() {
        val fees = parseStudentFees(
            Json.parseObject(
                """
                {"student_id":"s1","admission_no":"MSD1001","can_pay":true,"read_only":false,
                 "summary":{"currency":"INR","outstanding_paise":1600000,"open_invoices":1,
                   "overdue_count":1,"next_due_date":"2026-12-14",
                   "next_due_amount_paise":1600000,"next_due_invoice_id":"inv1",
                   "online_payment":$onlineDisabled},
                 "invoices":[
                   {"id":"inv1","invoice_number":"INV-2026-27-0001","student_id":"s1",
                    "display_name":"Aarav Verma","admission_no":"MSD1001","section":"A",
                    "grade":"VIII","term":"Term 2","academic_year":"2026-27",
                    "due_date":"2026-12-14","status":"partially_paid","is_overdue":true,
                    "subtotal_paise":2600000,"concession_paise":200000,
                    "late_fee_paise":50000,"late_fee_enabled":true,"total_paise":2450000,
                    "paid_paise":850000,"waived_paise":0,"balance_paise":1600000,
                    "is_demo":true,"waive_reason":null,"cancel_reason":null,
                    "online_payment":$onlineDisabled,"can_pay":true,"read_only":false,
                    "lines":[
                      {"id":"l1","kind":"fee","label":"Tuition Fee","amount_paise":2000000},
                      {"id":"l2","kind":"fee","label":"Transport Fee","amount_paise":400000},
                      {"id":"l3","kind":"fee","label":"Activity Fee","amount_paise":200000},
                      {"id":"l4","kind":"concession","label":"Demo concession",
                       "amount_paise":-200000}],
                    "payments":[
                      {"id":"p1","invoice_id":"inv1","student_id":"s1",
                       "amount_paise":850000,"currency":"INR","channel":"manual",
                       "mode":"upi_office","reference":"DEMO-UPI-1","status":"recorded",
                       "paid_on":"2026-12-21","receipt_id":"r1",
                       "receipt_number":"RCPT-2026-27-0001"}]}],
                 "payments":[
                   {"id":"p1","invoice_id":"inv1","student_id":"s1","amount_paise":850000,
                    "currency":"INR","channel":"manual","mode":"upi_office",
                    "reference":"DEMO-UPI-1","status":"recorded","paid_on":"2026-12-21",
                    "receipt_id":"r1","receipt_number":"RCPT-2026-27-0001"},
                   {"id":"p2","invoice_id":"inv1","student_id":"s1","amount_paise":100000,
                    "currency":"INR","channel":"manual","mode":"cash","reference":null,
                    "status":"reversed","paid_on":"2026-12-20","receipt_id":"r2",
                    "receipt_number":"RCPT-2026-27-0002",
                    "reversal_reason":"Entered against the wrong invoice"}],
                 "online_payment":$onlineDisabled}
                """.trimIndent(),
            ),
        )
        assertTrue(fees.canPay)
        assertFalse(fees.readOnly)
        assertEquals(1_600_000L, fees.summary!!.outstandingPaise)
        val invoice = fees.invoices.single()
        assertTrue(invoice.isOverdue)
        assertTrue(invoice.isOpen)
        assertEquals("Partially paid", invoiceStatusLabel(invoice.status))
        assertEquals(4, invoice.lines.size)
        assertEquals(-200_000L, invoice.lines.last().amountPaise)
        assertEquals("concession", invoice.lines.last().kind)
        assertEquals(50_000L, invoice.lateFeePaise)
        assertEquals(
            invoice.totalPaise - invoice.paidPaise, invoice.balancePaise,
        )
        assertEquals(2, fees.receipts.size)
        assertEquals("RCPT-2026-27-0001", fees.receipts[0].receiptNumber)
        assertFalse(fees.receipts[0].isVoid)
        assertTrue(fees.receipts[1].isVoid)
        assertEquals("UPI at school office", paymentModeLabel(fees.receipts[0].mode))
        assertEquals("Cash (school office)", paymentModeLabel("cash"))
        assertEquals("Reversed (void)", paymentStatusLabel("reversed"))
    }

    @Test
    fun `receipt detail parses void state and balance`() {
        val receipt = parseFeeReceipt(
            Json.parseObject(
                """
                {"id":"r2","receipt_number":"RCPT-2026-27-0002","sequence":2,
                 "payment_id":"p2","invoice_id":"inv1","invoice_number":"INV-2026-27-0001",
                 "student_id":"s1","display_name":"Aarav Verma","admission_no":"MSD1001",
                 "academic_year":"2026-27","amount_paise":100000,"currency":"INR",
                 "mode":"cash","reference":null,"channel":"manual",
                 "payment_status":"reversed","is_void":true,"paid_on":"2026-12-20",
                 "invoice_status":"partially_paid","invoice_balance_paise":1600000,
                 "issued_at":"2026-12-20T10:00:00+05:30","is_demo":true}
                """.trimIndent(),
            ),
        )
        assertTrue(receipt.isVoid)
        assertEquals(100_000L, receipt.amountPaise)
        assertEquals("₹1,000", formatPaiseINR(receipt.amountPaise))
        assertEquals(1_600_000L, receipt.invoiceBalancePaise)
        assertEquals("INV-2026-27-0001", receipt.invoiceNumber)
    }

    @Test
    fun `can_pay states decide the disabled pay label`() {
        // Guardian authorised to pay: disabled adapter label, never checkout.
        assertEquals(
            ONLINE_PAYMENT_DISABLED_LABEL,
            payButtonLabel("guardian", canPay = true, onlineLabel = null, 160_000),
        )
        assertEquals(
            "Online payment not enabled — school to choose provider",
            payButtonLabel(
                "guardian", canPay = true,
                onlineLabel = "Online payment not enabled — school to choose provider",
                balancePaise = 160_000,
            ),
        )
        // Guardian without can_pay: labelled not authorised.
        assertEquals(
            "Not authorised to pay — contact the school office",
            payButtonLabel("guardian", canPay = false, onlineLabel = null, 160_000),
        )
        // Nothing due: no payment action.
        assertEquals(
            "No balance due on this invoice",
            payButtonLabel("guardian", canPay = true, onlineLabel = null, 0),
        )
        // Student read-only view of the same payload shape.
        val studentFees = parseStudentFees(
            Json.parseObject(
                """{"student_id":"s1","can_pay":false,"read_only":true,"summary":null,""" +
                    """"invoices":[],"payments":[],"online_payment":$onlineDisabled}""",
            ),
        )
        assertFalse(studentFees.canPay)
        assertTrue(studentFees.readOnly)
        assertNull(studentFees.summary)
        assertTrue(studentFees.receipts.isEmpty())
    }

    @Test
    fun `missing fee shapes stay null instead of fabricated zeros`() {
        assertNull(parseFeesSummary(null))
        assertNull(parseFeesSummary(Json.parseObject("""{"currency":"INR"}""")))
        assertNull(parseFinanceSummary(null))
        assertNull(parseFinanceSummary(Json.parseObject("""{"outstanding_paise":5}""")))
        assertNull(parseOnlinePayment(null))
        // A server label always wins; a blank one falls back to the contract label.
        val blank = parseOnlinePayment(
            Json.parseObject("""{"enabled":false,"status":"disabled","label":""}"""),
        )
        assertEquals(ONLINE_PAYMENT_DISABLED_LABEL, blank!!.label)
        assertEquals("Accounts", roleLabel("accounts"))
        assertTrue(roleSubtitle("accounts").contains("Fees"))
    }
}

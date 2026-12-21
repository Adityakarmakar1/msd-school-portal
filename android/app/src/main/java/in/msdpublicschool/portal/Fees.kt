package `in`.msdpublicschool.portal

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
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
import androidx.compose.material.icons.outlined.AccountBalanceWallet
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.Groups
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.Receipt
import androidx.compose.material.icons.outlined.School
import androidx.compose.material.icons.outlined.Warning
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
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
import `in`.msdpublicschool.portal.designsystem.MsdCard
import `in`.msdpublicschool.portal.designsystem.MsdContextSelector
import `in`.msdpublicschool.portal.designsystem.MsdListRow
import `in`.msdpublicschool.portal.designsystem.MsdMetricCard
import `in`.msdpublicschool.portal.designsystem.MsdPrimaryButton
import `in`.msdpublicschool.portal.designsystem.MsdRadius
import `in`.msdpublicschool.portal.designsystem.MsdSectionTitle
import `in`.msdpublicschool.portal.designsystem.MsdStatusPill
import `in`.msdpublicschool.portal.designsystem.MsdThemeTokens
import `in`.msdpublicschool.portal.designsystem.PillTone
import kotlinx.coroutines.launch

/**
 * M5 fees (docs/M5_API_CONTRACT.md).
 *
 * Parent/guardian: per linked child dues, invoices and receipts, with the
 * Pay button honestly disabled (no payment gateway has been chosen by the
 * school) or labelled not-authorised when the link's can_pay is off.
 * Student: own fees read-only (STU-07) — no Pay button, no initiation call.
 * Accounts/admin/principal: finance summary only; the full finance console
 * is the admin web app. Teacher: no fee UI and no fee API calls.
 * Amounts are integer paise from the API, shown as INR. Nothing is faked:
 * a payment appears only after the server records it.
 */

private class FeesLoad<T>(val value: T?, val cachedAt: Long?, val error: String?)

/** Load with offline-cache fallback (stale banner + retry), like M3/M4. */
private suspend fun <T> loadFeesCached(
    state: PortalState,
    cacheKey: String,
    path: String,
    parse: (Map<String, Any?>) -> T,
): FeesLoad<T> {
    return try {
        val raw = state.api.requestRaw("GET", path)
        val parsed = parse(Json.parseObject(raw))
        state.store.cachePayload(state.cacheOwner, cacheKey, raw)
        FeesLoad(parsed, null, null)
    } catch (e: SessionExpiredException) {
        state.onSessionExpired()
        FeesLoad(null, null, e.message)
    } catch (e: Exception) {
        val cached = state.store.cachedPayload(state.cacheOwner, cacheKey)
        if (cached != null) {
            try {
                return FeesLoad(parse(Json.parseObject(cached.first)), cached.second, e.message)
            } catch (ignored: Exception) { /* fall through to the error */ }
        }
        FeesLoad(null, null, e.message)
    }
}

@Composable
fun FeesScreen(state: PortalState, onBack: () -> Unit, onSwitchChild: () -> Unit) {
    when (state.activeRole) {
        "student", "guardian" -> FamilyFeesScreen(state, onBack, onSwitchChild)
        "accounts", "school_admin", "principal" -> StaffFeesScreen(state, onBack)
        else -> {
            // Teacher (and any unknown role): no fee UI, no fee API call.
            val colors = MsdThemeTokens.colors
            DetailHeader("Fees", state.user?.displayName, onBack = onBack)
            ContentSheet {
                EmptyCard(
                    Icons.Outlined.Lock, "Fees are not available for this role",
                    "Fee information is shown to students, parents/guardians and the " +
                        "school finance team only.",
                )
                Spacer(Modifier.height(8.dp))
                Text(
                    "Please contact the school office for fee queries.",
                    style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                )
            }
        }
    }
}

// ------------------------------------------------------- student / parent

@Composable
private fun FamilyFeesScreen(state: PortalState, onBack: () -> Unit, onSwitchChild: () -> Unit) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    val role = state.activeRole
    val child = state.selectedChild
    var fees by remember { mutableStateOf<StudentFees?>(null) }
    var cachedAt by remember { mutableStateOf<Long?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(true) }
    var openInvoiceId by remember { mutableStateOf<String?>(null) }
    var openReceipt by remember { mutableStateOf<FeePayment?>(null) }

    val who = if (role == "guardian") child?.displayName else state.user?.displayName
    val cacheKey = "fees_${if (role == "guardian") child?.studentId ?: "none" else "me"}"

    suspend fun load() {
        loading = true
        val path = when {
            role == "student" -> "/v1/fees/me"
            role == "guardian" && child != null -> "/v1/fees/students/${child.studentId}"
            else -> null
        }
        if (path == null) {
            fees = null
            error = "No linked child is selected. Please contact the school office " +
                "if your child should be linked to your account."
            loading = false
            return
        }
        val result = loadFeesCached(state, cacheKey, path, ::parseStudentFees)
        fees = result.value; cachedAt = result.cachedAt; error = result.error
        loading = false
    }

    LaunchedEffect(role, child?.studentId) {
        openInvoiceId = null
        openReceipt = null
        load()
    }

    val currentFees = fees
    val openInvoice = currentFees?.invoices?.firstOrNull { it.id == openInvoiceId }
    BackHandler(enabled = openReceipt != null || openInvoice != null) {
        if (openReceipt != null) openReceipt = null else openInvoiceId = null
    }

    if (openReceipt != null && currentFees != null) {
        ReceiptDetailScreen(
            state = state,
            payment = openReceipt!!,
            studentId = currentFees.studentId,
            onBack = { openReceipt = null },
        )
        return
    }
    if (openInvoice != null) {
        InvoiceDetailScreen(
            role = role,
            invoice = openInvoice,
            canPay = currentFees?.canPay ?: false,
            onBack = { openInvoiceId = null },
            onOpenReceipt = { openReceipt = it },
        )
        return
    }

    DetailHeader("Fees", who, onBack = onBack)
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
        RefreshRow(
            if (role == "student") "Your fee dues, invoices and receipts (read-only)"
            else "Fee dues, invoices and receipts",
            loading,
        ) { scope.launch { load() } }
        Spacer(Modifier.height(8.dp))
        if (cachedAt != null) {
            OfflineBanner(cachedAt!!, error) { scope.launch { load() } }
            Spacer(Modifier.height(12.dp))
        }
        when {
            loading && currentFees == null -> LoadingCard("Loading fees…")
            currentFees == null -> ErrorCard(error ?: "Could not load fees.") {
                scope.launch { load() }
            }
            else -> {
                DuesSummaryCard(role, currentFees)
                Spacer(Modifier.height(12.dp))
                MsdSectionTitle("Invoices")
                Spacer(Modifier.height(8.dp))
                if (currentFees.invoices.isEmpty()) {
                    EmptyCard(
                        Icons.Outlined.AccountBalanceWallet, "No invoices yet",
                        "No fee invoice has been issued yet. Invoices issued by the " +
                            "school office will appear here.",
                    )
                } else {
                    currentFees.invoices.forEach { invoice ->
                        InvoiceRow(invoice) { openInvoiceId = invoice.id }
                        Spacer(Modifier.height(10.dp))
                    }
                }
                Spacer(Modifier.height(6.dp))
                MsdSectionTitle("Receipts")
                Spacer(Modifier.height(8.dp))
                if (currentFees.receipts.isEmpty()) {
                    EmptyCard(
                        Icons.Outlined.Receipt, "No receipts yet",
                        "When a payment is recorded by the school office, its receipt " +
                            "will appear here.",
                    )
                } else {
                    MsdCard {
                        Column {
                            currentFees.receipts.forEach { payment ->
                                ReceiptRow(payment) { openReceipt = payment }
                            }
                        }
                    }
                }
                if (currentFees.invoices.any { it.isDemo }) {
                    Spacer(Modifier.height(12.dp))
                    Text(
                        "Demo fee amounts (synthetic) — these are not the school's " +
                            "confirmed fee policy.",
                        style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                    )
                }
            }
        }
    }
}

@Composable
private fun DuesSummaryCard(role: String?, fees: StudentFees) {
    val colors = MsdThemeTokens.colors
    val summary = fees.summary
    MsdCard {
        Column {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(
                    Icons.Outlined.AccountBalanceWallet, contentDescription = null,
                    tint = colors.accentText, modifier = Modifier.size(24.dp),
                )
                Spacer(Modifier.width(10.dp))
                Column(Modifier.weight(1f)) {
                    Text(
                        "Outstanding dues",
                        style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
                    )
                    Text(
                        summary?.let { formatPaiseINR(it.outstandingPaise) } ?: "Unavailable",
                        style = MaterialTheme.typography.headlineMedium,
                        color = if ((summary?.overdueCount ?: 0) > 0) colors.error
                        else colors.textPrimary,
                        fontWeight = FontWeight.Bold,
                    )
                }
                if (role == "student") {
                    MsdStatusPill("Read-only", PillTone.Info)
                }
            }
            Spacer(Modifier.height(8.dp))
            if (summary == null) {
                Text(
                    "Dues summary is unavailable right now. Pull Refresh to try again.",
                    style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                )
            } else if (summary.outstandingPaise <= 0L) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(
                        Icons.Outlined.CheckCircle, contentDescription = null,
                        tint = colors.successText, modifier = Modifier.size(20.dp),
                    )
                    Spacer(Modifier.width(8.dp))
                    Text(
                        "No dues outstanding. Thank you.",
                        style = MaterialTheme.typography.bodyMedium, color = colors.successText,
                    )
                }
            } else {
                Text(
                    listOfNotNull(
                        summary.nextDueDate?.let { "Next due ${formatDate(it)}" },
                        summary.nextDueAmountPaise?.let { formatPaiseINR(it) },
                        "${summary.openInvoices} open invoice(s)",
                    ).joinToString(" · "),
                    style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                )
            }
            if ((summary?.overdueCount ?: 0) > 0) {
                Spacer(Modifier.height(10.dp))
                Row(
                    Modifier.fillMaxWidth()
                        .clip(RoundedCornerShape(MsdRadius.compactCard))
                        .background(colors.errorSurface)
                        .border(1.dp, colors.error.copy(alpha = 0.6f), RoundedCornerShape(MsdRadius.compactCard))
                        .padding(12.dp)
                        .semantics {
                            contentDescription =
                                "${summary!!.overdueCount} overdue invoice(s)"
                        },
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(
                        Icons.Outlined.Warning, contentDescription = null,
                        tint = colors.error, modifier = Modifier.size(22.dp),
                    )
                    Spacer(Modifier.width(10.dp))
                    Text(
                        "${summary!!.overdueCount} invoice(s) overdue — please pay at " +
                            "the school office or contact the office for help.",
                        style = MaterialTheme.typography.bodyMedium, color = colors.error,
                    )
                }
            }
            Spacer(Modifier.height(14.dp))
            PaySection(
                role = role,
                canPay = fees.canPay,
                onlineLabel = (fees.onlinePayment ?: summary?.onlinePayment)?.label,
                balancePaise = summary?.nextDueAmountPaise ?: summary?.outstandingPaise ?: 0L,
            )
        }
    }
}

/**
 * Honestly-disabled Pay button + labelled manual-payment guidance.
 * Student/staff get no button at all; guardian can_pay decides the label.
 * No initiation call is made and no checkout is ever shown.
 */
@Composable
private fun PaySection(
    role: String?,
    canPay: Boolean,
    onlineLabel: String?,
    balancePaise: Long,
) {
    val colors = MsdThemeTokens.colors
    val label = payButtonLabel(role, canPay, onlineLabel, balancePaise)
    if (role == "student") {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(
                Icons.Outlined.Lock, contentDescription = null,
                tint = colors.textMuted, modifier = Modifier.size(18.dp),
            )
            Spacer(Modifier.width(8.dp))
            Text(
                "Student fee view is read-only — payment is made by a parent/guardian " +
                    "or at the school office.",
                style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
            )
        }
    } else if (label != null && balancePaise > 0L) {
        MsdPrimaryButton(text = label, onClick = {}, enabled = false)
        Spacer(Modifier.height(8.dp))
        Text(
            if (canPay) {
                "Online payment will switch on only after the school chooses a " +
                    "payment provider. Nothing is charged from this app today."
            } else {
                "Your account is not authorised to pay for this child. Please " +
                    "contact the school office."
            },
            style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
        )
    }
    Spacer(Modifier.height(10.dp))
    Text(
        "Manual payment (information only): pay at the school office — cash, " +
            "cheque, UPI at the office or bank transfer. The office records the " +
            "payment and issues a receipt, which then appears in Receipts above.",
        style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
    )
}

@Composable
private fun InvoiceRow(invoice: FeeInvoice, onClick: () -> Unit) {
    val colors = MsdThemeTokens.colors
    MsdCard(onClick = onClick) {
        Row(
            Modifier.fillMaxWidth().heightIn(min = 64.dp)
                .semantics {
                    contentDescription = "Invoice ${invoice.invoiceNumber}, " +
                        "${invoiceStatusLabel(invoice.status)}" +
                        (if (invoice.isOverdue) ", overdue" else "") +
                        ", balance ${formatPaiseINR(invoice.balancePaise)}"
                },
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(
                Icons.Outlined.AccountBalanceWallet, contentDescription = null,
                tint = if (invoice.isOverdue) colors.error else colors.accentText,
                modifier = Modifier.size(24.dp),
            )
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(
                    invoice.invoiceNumber,
                    style = MaterialTheme.typography.titleSmall, color = colors.textPrimary,
                )
                Text(
                    listOfNotNull(
                        invoice.term,
                        invoice.dueDate?.let { "Due ${formatDate(it)}" },
                        if (invoice.isDemo) "Demo amount" else null,
                    ).joinToString(" · "),
                    style = MaterialTheme.typography.bodySmall,
                    color = if (invoice.isOverdue) colors.error else colors.textSecondary,
                )
                Text(
                    "Total ${formatPaiseINR(invoice.totalPaise)} · " +
                        "Paid ${formatPaiseINR(invoice.paidPaise)} · " +
                        "Balance ${formatPaiseINR(invoice.balancePaise)}",
                    style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
                )
            }
            Spacer(Modifier.width(8.dp))
            Column(horizontalAlignment = Alignment.End) {
                if (invoice.isOverdue) {
                    MsdStatusPill("Overdue", PillTone.Error)
                    Spacer(Modifier.height(4.dp))
                }
                MsdStatusPill(invoiceStatusLabel(invoice.status), invoiceTone(invoice))
            }
            Text("›", style = MaterialTheme.typography.titleLarge, color = colors.textMuted)
        }
    }
}

private fun invoiceTone(invoice: FeeInvoice): PillTone = when {
    invoice.isOverdue -> PillTone.Error
    invoice.status == "paid" -> PillTone.Success
    invoice.status == "partially_paid" -> PillTone.Warning
    invoice.status == "waived" || invoice.status == "cancelled" -> PillTone.Neutral
    else -> PillTone.Info
}

@Composable
private fun ReceiptRow(payment: FeePayment, onClick: () -> Unit) {
    val colors = MsdThemeTokens.colors
    MsdListRow(
        title = payment.receiptNumber ?: "Receipt",
        subtitle = listOfNotNull(
            formatPaiseINR(payment.amountPaise),
            paymentModeLabel(payment.mode),
            payment.paidOn?.let { formatDate(it) },
            if (payment.isVoid) "Void — payment reversed" else null,
        ).joinToString(" · "),
        icon = Icons.Outlined.Receipt,
        pill = if (payment.isVoid) "Void" to PillTone.Error
        else paymentStatusLabel(payment.status) to PillTone.Success,
        showChevron = true,
        onClick = onClick,
    )
    if (payment.isVoid && !payment.reversalReason.isNullOrBlank()) {
        Text(
            "Reversal reason: ${payment.reversalReason}",
            style = MaterialTheme.typography.bodySmall, color = colors.error,
            modifier = Modifier.padding(start = 12.dp, bottom = 8.dp),
        )
    }
}

// ------------------------------------------------------------ invoice detail

@Composable
private fun InvoiceDetailScreen(
    role: String?,
    invoice: FeeInvoice,
    canPay: Boolean,
    onBack: () -> Unit,
    onOpenReceipt: (FeePayment) -> Unit,
) {
    val colors = MsdThemeTokens.colors
    DetailHeader("Invoice", invoice.invoiceNumber, onBack = onBack)
    ContentSheet {
        MsdCard {
            Column {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text(
                            invoice.displayName,
                            style = MaterialTheme.typography.titleMedium,
                            color = colors.textPrimary,
                        )
                        Text(
                            listOfNotNull(
                                invoice.classLabel,
                                invoice.admissionNo?.let { "Adm. $it" },
                                invoice.term,
                                invoice.academicYear,
                            ).joinToString(" · "),
                            style = MaterialTheme.typography.bodySmall,
                            color = colors.textSecondary,
                        )
                        Text(
                            invoice.dueDate?.let { "Due date ${formatDate(it)}" } ?: "Due date —",
                            style = MaterialTheme.typography.bodySmall,
                            color = if (invoice.isOverdue) colors.error else colors.textSecondary,
                        )
                    }
                    Column(horizontalAlignment = Alignment.End) {
                        if (invoice.isOverdue) {
                            MsdStatusPill("Overdue", PillTone.Error)
                            Spacer(Modifier.height(4.dp))
                        }
                        MsdStatusPill(invoiceStatusLabel(invoice.status), invoiceTone(invoice))
                    }
                }
                if (invoice.isDemo) {
                    Spacer(Modifier.height(8.dp))
                    Text(
                        "Demo fee amount (synthetic) — not the school's confirmed fee policy.",
                        style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                    )
                }
                Spacer(Modifier.height(14.dp))
                MsdSectionTitle("Fee breakdown")
                Spacer(Modifier.height(6.dp))
                if (invoice.lines.isEmpty()) {
                    Text(
                        "No line items on this invoice.",
                        style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                    )
                } else {
                    invoice.lines.forEach { line ->
                        AmountRow(
                            label = if (line.kind == "concession") {
                                "Concession — ${line.label}"
                            } else line.label,
                            amountPaise = line.amountPaise,
                            valueColor = if (line.amountPaise < 0) colors.successText else null,
                        )
                    }
                }
                Spacer(Modifier.height(8.dp))
                AmountRow("Subtotal", invoice.subtotalPaise)
                if (invoice.concessionPaise > 0) {
                    AmountRow(
                        "Concessions", -invoice.concessionPaise,
                        valueColor = colors.successText,
                    )
                }
                if (invoice.lateFeePaise > 0) {
                    AmountRow("Late fee", invoice.lateFeePaise, valueColor = colors.error)
                } else if (invoice.lateFeeEnabled) {
                    Text(
                        "A late fee may apply after the due date (see school office).",
                        style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                    )
                }
                AmountRow("Total", invoice.totalPaise, bold = true)
                AmountRow("Paid", invoice.paidPaise, valueColor = colors.successText)
                if (invoice.waivedPaise > 0) {
                    AmountRow("Waived", invoice.waivedPaise)
                }
                AmountRow(
                    "Balance due", invoice.balancePaise, bold = true,
                    valueColor = if (invoice.isOverdue) colors.error else null,
                )
                invoice.waiveReason?.takeIf { it.isNotBlank() }?.let {
                    Spacer(Modifier.height(6.dp))
                    Text(
                        "Waiver reason: $it",
                        style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
                    )
                }
                invoice.cancelReason?.takeIf { it.isNotBlank() }?.let {
                    Spacer(Modifier.height(6.dp))
                    Text(
                        "Cancellation reason: $it",
                        style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
                    )
                }
                Spacer(Modifier.height(14.dp))
                if (invoice.isOpen) {
                    PaySection(
                        role = role,
                        canPay = invoice.canPay ?: canPay,
                        onlineLabel = invoice.onlinePayment?.label,
                        balancePaise = invoice.balancePaise,
                    )
                } else {
                    Text(
                        when (invoice.status) {
                            "paid" -> "This invoice is fully paid. No payment is due."
                            "waived" -> "This invoice was waived by the school office. " +
                                "No payment is due."
                            "cancelled" -> "This invoice was cancelled by the school office. " +
                                "No payment is due."
                            else -> "No balance is due on this invoice."
                        },
                        style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                    )
                    if (role == "student") {
                        Spacer(Modifier.height(8.dp))
                        PaySection(role, canPay = false, onlineLabel = null, balancePaise = 0L)
                    }
                }
            }
        }
        Spacer(Modifier.height(12.dp))
        MsdSectionTitle("Payments on this invoice")
        Spacer(Modifier.height(8.dp))
        if (invoice.payments.isEmpty()) {
            EmptyCard(
                Icons.Outlined.Receipt, "No payments recorded",
                "Payments recorded by the school office will appear here with receipts.",
            )
        } else {
            MsdCard {
                Column {
                    invoice.payments.forEach { payment ->
                        if (!payment.receiptNumber.isNullOrBlank() &&
                            !payment.receiptId.isNullOrBlank()
                        ) {
                            ReceiptRow(payment) { onOpenReceipt(payment) }
                        } else {
                            MsdListRow(
                                title = "${formatPaiseINR(payment.amountPaise)} · " +
                                    paymentModeLabel(payment.mode),
                                subtitle = listOfNotNull(
                                    payment.paidOn?.let { formatDate(it) },
                                    payment.reference,
                                ).joinToString(" · "),
                                icon = Icons.Outlined.Receipt,
                                pill = paymentStatusLabel(payment.status) to PillTone.Neutral,
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun AmountRow(
    label: String,
    amountPaise: Long,
    bold: Boolean = false,
    valueColor: androidx.compose.ui.graphics.Color? = null,
) {
    val colors = MsdThemeTokens.colors
    Row(
        Modifier.fillMaxWidth().heightIn(min = 48.dp).padding(vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            label,
            style = MaterialTheme.typography.bodyMedium,
            color = colors.textPrimary,
            fontWeight = if (bold) FontWeight.Bold else FontWeight.Normal,
            modifier = Modifier.weight(1f),
        )
        Text(
            formatPaiseINR(amountPaise),
            style = MaterialTheme.typography.bodyMedium,
            color = valueColor ?: colors.textPrimary,
            fontWeight = if (bold) FontWeight.Bold else FontWeight.Normal,
        )
    }
}

// ------------------------------------------------------------ receipt detail

@Composable
private fun ReceiptDetailScreen(
    state: PortalState,
    payment: FeePayment,
    studentId: String,
    onBack: () -> Unit,
) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    var receipt by remember(payment.receiptId) { mutableStateOf<FeeReceipt?>(null) }
    var cachedAt by remember { mutableStateOf<Long?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(true) }

    suspend fun load() {
        loading = true
        val receiptId = payment.receiptId
        if (receiptId.isNullOrBlank()) {
            error = "This payment has no receipt."
            loading = false
            return
        }
        val result = loadFeesCached(
            state, "receipt_${studentId}_$receiptId", "/v1/receipts/$receiptId",
            ::parseFeeReceipt,
        )
        receipt = result.value; cachedAt = result.cachedAt; error = result.error
        loading = false
    }

    LaunchedEffect(payment.receiptId) { load() }

    DetailHeader("Receipt", payment.receiptNumber, onBack = onBack)
    ContentSheet {
        RefreshRow("Issued by the school office", loading) { scope.launch { load() } }
        Spacer(Modifier.height(8.dp))
        if (cachedAt != null) {
            OfflineBanner(cachedAt!!, error) { scope.launch { load() } }
            Spacer(Modifier.height(12.dp))
        }
        val current = receipt
        when {
            loading && current == null -> LoadingCard("Loading receipt…")
            current == null -> ErrorCard(error ?: "Could not load this receipt.") {
                scope.launch { load() }
            }
            else -> MsdCard {
                Column {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(
                            Icons.Outlined.Receipt, contentDescription = null,
                            tint = if (current.isVoid) colors.error else colors.successText,
                            modifier = Modifier.size(28.dp),
                        )
                        Spacer(Modifier.width(12.dp))
                        Column(Modifier.weight(1f)) {
                            Text(
                                current.receiptNumber,
                                style = MaterialTheme.typography.titleMedium,
                                color = colors.textPrimary,
                            )
                            Text(
                                listOfNotNull(
                                    current.displayName,
                                    current.admissionNo?.let { "Adm. $it" },
                                    current.academicYear,
                                ).joinToString(" · "),
                                style = MaterialTheme.typography.bodySmall,
                                color = colors.textSecondary,
                            )
                        }
                        MsdStatusPill(
                            if (current.isVoid) "Void" else "Valid",
                            if (current.isVoid) PillTone.Error else PillTone.Success,
                        )
                    }
                    if (current.isVoid) {
                        Spacer(Modifier.height(10.dp))
                        Text(
                            "This receipt is void because the payment was reversed by " +
                                "the school office. The receipt is kept for the record " +
                                "and the amount is due again unless the office says otherwise.",
                            style = MaterialTheme.typography.bodyMedium, color = colors.error,
                        )
                    }
                    Spacer(Modifier.height(12.dp))
                    AmountRow("Amount received", current.amountPaise, bold = true)
                    DetailRow("Payment mode", paymentModeLabel(current.mode))
                    DetailRow("Paid on", current.paidOn?.let { formatDate(it) } ?: "—")
                    DetailRow(
                        "Payment status",
                        current.paymentStatus?.let { paymentStatusLabel(it) } ?: "—",
                    )
                    current.reference?.takeIf { it.isNotBlank() }?.let {
                        DetailRow("Reference", it)
                    }
                    DetailRow("Invoice", current.invoiceNumber ?: "—")
                    DetailRow(
                        "Invoice status",
                        current.invoiceStatus?.let { invoiceStatusLabel(it) } ?: "—",
                    )
                    current.invoiceBalancePaise?.let {
                        AmountRow("Invoice balance after this payment", it)
                    }
                    current.issuedAt?.let {
                        DetailRow("Issued", formatDateTime(it))
                    }
                    if (current.isDemo) {
                        Spacer(Modifier.height(8.dp))
                        Text(
                            "Demo receipt (synthetic data).",
                            style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun DetailRow(label: String, value: String) {
    val colors = MsdThemeTokens.colors
    Row(
        Modifier.fillMaxWidth().heightIn(min = 48.dp).padding(vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            label, style = MaterialTheme.typography.bodyMedium,
            color = colors.textSecondary, modifier = Modifier.weight(1f),
        )
        Text(
            value, style = MaterialTheme.typography.bodyMedium, color = colors.textPrimary,
        )
    }
}

// ------------------------------------------------- accounts / admin / principal

@Composable
private fun StaffFeesScreen(state: PortalState, onBack: () -> Unit) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    val role = state.activeRole
    var summary by remember { mutableStateOf<FinanceSummary?>(null) }
    var cachedAt by remember { mutableStateOf<Long?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(true) }

    suspend fun load() {
        loading = true
        // Prefer the fresh summary endpoint; the dashboard card shows the same shape.
        val result = loadFeesCached(
            state, "fees_summary_${role ?: "staff"}", "/v1/finance/summary",
            ::parseFinanceSummary,
        )
        summary = result.value ?: state.dashboard?.finance
        cachedAt = result.cachedAt
        error = if (result.value == null && summary != null) {
            "Showing the dashboard summary; refresh failed: ${result.error ?: ""}"
        } else result.error
        loading = false
    }

    LaunchedEffect(role) { load() }

    DetailHeader("Fees summary", role?.let(::roleLabel), onBack = onBack)
    ContentSheet {
        if (role == "principal") {
            Row(verticalAlignment = Alignment.CenterVertically) {
                MsdStatusPill("Read-only", PillTone.Info)
                Spacer(Modifier.width(8.dp))
                Text(
                    "Principal view is read-only; finance changes are made by " +
                        "Accounts / School Admin in the admin console.",
                    style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
                )
            }
            Spacer(Modifier.height(12.dp))
        }
        RefreshRow("School finance at a glance", loading) { scope.launch { load() } }
        Spacer(Modifier.height(8.dp))
        if (cachedAt != null) {
            OfflineBanner(cachedAt!!, error) { scope.launch { load() } }
            Spacer(Modifier.height(12.dp))
        } else if (error != null && summary != null) {
            Text(
                error!!, style = MaterialTheme.typography.bodySmall, color = colors.warningText,
            )
            Spacer(Modifier.height(8.dp))
        }
        val current = summary
        when {
            loading && current == null -> LoadingCard("Loading fees summary…")
            current == null -> ErrorCard(error ?: "Could not load the fees summary.") {
                scope.launch { load() }
            }
            else -> {
                Row(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    MsdMetricCard(
                        Icons.Outlined.Receipt, "Collections today",
                        formatPaiseINR(current.collectionsTodayPaise),
                        modifier = Modifier.weight(1f),
                        caption = "${current.collectionsTodayCount} payment(s) recorded today",
                        valueColor = colors.successText,
                    )
                    MsdMetricCard(
                        Icons.Outlined.AccountBalanceWallet, "Outstanding",
                        formatPaiseINR(current.outstandingTotalPaise),
                        modifier = Modifier.weight(1f),
                        caption = "${current.openInvoices} open invoice(s)",
                        valueColor = if (current.overdueCount > 0) colors.error
                        else colors.textPrimary,
                    )
                }
                Spacer(Modifier.height(12.dp))
                Row(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    MsdMetricCard(
                        Icons.Outlined.Warning, "Overdue",
                        "${current.overdueCount}",
                        modifier = Modifier.weight(1f),
                        caption = "Invoice(s) past due date with a balance",
                        valueColor = if (current.overdueCount > 0) colors.error
                        else colors.successText,
                    )
                    MsdMetricCard(
                        Icons.Outlined.Groups, "Open invoices",
                        "${current.openInvoices}",
                        modifier = Modifier.weight(1f),
                        caption = "Unpaid or partially paid",
                    )
                }
                Spacer(Modifier.height(12.dp))
                MsdCard {
                    Column {
                        MsdSectionTitle("Invoices by status")
                        Spacer(Modifier.height(6.dp))
                        if (current.invoicesByStatus.isEmpty()) {
                            Text(
                                "No invoices issued yet.",
                                style = MaterialTheme.typography.bodyMedium,
                                color = colors.textSecondary,
                            )
                        } else {
                            listOf("unpaid", "partially_paid", "paid", "waived", "cancelled")
                                .forEach { status ->
                                    DetailRow(
                                        invoiceStatusLabel(status),
                                        "${current.invoicesByStatus[status] ?: 0}",
                                    )
                                }
                        }
                    }
                }
                Spacer(Modifier.height(12.dp))
                MsdCard {
                    Column {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Icon(
                                Icons.Outlined.Lock, contentDescription = null,
                                tint = colors.textMuted, modifier = Modifier.size(20.dp),
                            )
                            Spacer(Modifier.width(8.dp))
                            Text(
                                current.onlinePayment?.label
                                    ?: ONLINE_PAYMENT_DISABLED_LABEL,
                                style = MaterialTheme.typography.titleSmall,
                                color = colors.textPrimary,
                            )
                        }
                        Spacer(Modifier.height(8.dp))
                        Text(
                            "This app shows the finance summary only. Recording manual " +
                                "payments, concessions, waivers, invoice generation and " +
                                "receipts are done in the admin web console" +
                                if (role == "principal") {
                                    " (read-only for the Principal role)."
                                } else {
                                    "."
                                },
                            style = MaterialTheme.typography.bodyMedium,
                            color = colors.textSecondary,
                        )
                        Spacer(Modifier.height(6.dp))
                        Text(
                            "Demo fee amounts are synthetic and are not the school's " +
                                "confirmed fee policy.",
                            style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                        )
                    }
                }
            }
        }
    }
}

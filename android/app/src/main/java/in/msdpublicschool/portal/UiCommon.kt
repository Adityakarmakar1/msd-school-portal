package `in`.msdpublicschool.portal

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.CloudOff
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import `in`.msdpublicschool.portal.designsystem.MsdAvatarInitials
import `in`.msdpublicschool.portal.designsystem.MsdCard
import `in`.msdpublicschool.portal.designsystem.MsdRadius
import `in`.msdpublicschool.portal.designsystem.MsdSecondaryButton
import `in`.msdpublicschool.portal.designsystem.MsdSpacing
import `in`.msdpublicschool.portal.designsystem.MsdThemeTokens
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

/** Official logo, unmodified, always inside a white rounded tile (it has a white background). */
@Composable
fun SchoolLogoTile(sizeDp: Int = 104) {
    val colors = MsdThemeTokens.colors
    Box(
        Modifier
            .size(sizeDp.dp)
            .clip(RoundedCornerShape(24.dp))
            .background(Color.White)
            .border(1.dp, colors.outline, RoundedCornerShape(24.dp))
            .padding(8.dp)
            .semantics { contentDescription = "MSD Public School logo" },
        contentAlignment = Alignment.Center,
    ) {
        Image(
            painter = painterResource(R.drawable.school_logo),
            contentDescription = null,
            modifier = Modifier.fillMaxWidth(),
            contentScale = ContentScale.Fit,
        )
    }
}

@Composable
fun HomeHeader(
    name: String,
    contextLine: String,
    unreadNotifications: Int,
    onNotifications: () -> Unit,
) {
    val colors = MsdThemeTokens.colors
    Box(
        Modifier
            .fillMaxWidth()
            .background(Brush.verticalGradient(listOf(colors.header, colors.headerDeep)))
            .statusBarsPadding()
            .padding(horizontal = MsdSpacing.gutter, vertical = 18.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            MsdAvatarInitials(name, 48)
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text("MSD Public School", style = MaterialTheme.typography.bodySmall, color = colors.headerMuted)
                Text(name, style = MaterialTheme.typography.titleLarge, color = colors.headerText)
                Text(contextLine, style = MaterialTheme.typography.bodySmall, color = colors.headerMuted)
            }
            Box {
                IconButton(onClick = onNotifications) {
                    Icon(
                        Icons.Outlined.Notifications,
                        contentDescription = "Notifications, $unreadNotifications unread",
                        tint = colors.headerText,
                    )
                }
                if (unreadNotifications > 0) {
                    Box(
                        Modifier.align(Alignment.TopEnd).size(18.dp).clip(CircleShape)
                            .background(colors.primary),
                        contentAlignment = Alignment.Center,
                    ) {
                        Text(
                            if (unreadNotifications > 9) "9+" else "$unreadNotifications",
                            style = MaterialTheme.typography.labelMedium,
                            color = colors.onPrimary,
                            fontWeight = FontWeight.Bold,
                        )
                    }
                }
            }
        }
    }
}

@Composable
fun DetailHeader(title: String, subtitle: String? = null, onBack: (() -> Unit)? = null) {
    val colors = MsdThemeTokens.colors
    Box(
        Modifier
            .fillMaxWidth()
            .background(Brush.verticalGradient(listOf(colors.header, colors.headerDeep)))
            .statusBarsPadding()
            .padding(horizontal = MsdSpacing.gutter, vertical = 12.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            if (onBack != null) {
                IconButton(onClick = onBack) {
                    Icon(
                        Icons.AutoMirrored.Outlined.ArrowBack,
                        contentDescription = "Back",
                        tint = colors.headerText,
                    )
                }
                Spacer(Modifier.width(4.dp))
            }
            Column {
                Text(title, style = MaterialTheme.typography.titleLarge, color = colors.headerText)
                if (subtitle != null) {
                    Text(subtitle, style = MaterialTheme.typography.bodySmall, color = colors.headerMuted)
                }
            }
        }
    }
}

@Composable
fun ContentSheet(content: @Composable () -> Unit) {
    val colors = MsdThemeTokens.colors
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(topStart = 24.dp, topEnd = 24.dp))
            .background(colors.background)
            .padding(horizontal = MsdSpacing.gutter, vertical = 16.dp),
    ) { content() }
}

/** Honest stale-data banner: cached content is never presented as fresh. */
@Composable
fun OfflineBanner(cachedAtMillis: Long, error: String?, onRetry: () -> Unit) {
    val colors = MsdThemeTokens.colors
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(MsdRadius.compactCard))
            .background(colors.warningSurface)
            .border(1.dp, colors.warning.copy(alpha = 0.6f), RoundedCornerShape(MsdRadius.compactCard))
            .semantics { liveRegion = LiveRegionMode.Polite }
            .padding(14.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Outlined.CloudOff, contentDescription = null, tint = colors.warningText, modifier = Modifier.size(22.dp))
            Spacer(Modifier.width(10.dp))
            Column(Modifier.weight(1f)) {
                Text(
                    "Offline — showing saved data from ${formatTimestamp(cachedAtMillis)}",
                    style = MaterialTheme.typography.titleSmall, color = colors.warningText,
                )
                Text(
                    error ?: "This may not be up to date.",
                    style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
                )
            }
        }
        Spacer(Modifier.height(10.dp))
        MsdSecondaryButton("Retry", onClick = onRetry)
    }
}

@Composable
fun ErrorCard(message: String, onRetry: (() -> Unit)? = null) {
    val colors = MsdThemeTokens.colors
    MsdCard {
        Column(Modifier.semantics { liveRegion = LiveRegionMode.Polite }) {
            Text("Something went wrong", style = MaterialTheme.typography.titleSmall, color = colors.error)
            Spacer(Modifier.height(6.dp))
            Text(message, style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary)
            if (onRetry != null) {
                Spacer(Modifier.height(12.dp))
                MsdSecondaryButton("Retry", onClick = onRetry)
            }
        }
    }
}

@Composable
fun EmptyCard(icon: ImageVector, title: String, message: String) {
    val colors = MsdThemeTokens.colors
    MsdCard {
        Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
            Icon(icon, contentDescription = null, tint = colors.textMuted, modifier = Modifier.size(36.dp))
            Spacer(Modifier.height(10.dp))
            Text(title, style = MaterialTheme.typography.titleSmall, color = colors.textPrimary)
            Spacer(Modifier.height(4.dp))
            Text(message, style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary)
        }
    }
}

@Composable
fun LoadingCard(message: String = "Loading…") {
    val colors = MsdThemeTokens.colors
    MsdCard {
        Row(
            Modifier.fillMaxWidth().heightIn(min = 72.dp)
                .semantics { liveRegion = LiveRegionMode.Polite },
            verticalAlignment = Alignment.CenterVertically,
        ) {
            CircularProgressIndicator(color = colors.primary, modifier = Modifier.size(28.dp))
            Spacer(Modifier.width(14.dp))
            Text(message, style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary)
        }
    }
}

@Composable
fun RefreshRow(label: String, refreshing: Boolean, onRefresh: () -> Unit) {
    val colors = MsdThemeTokens.colors
    Row(
        Modifier.fillMaxWidth().heightIn(min = 48.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(label, style = MaterialTheme.typography.bodySmall, color = colors.textMuted, modifier = Modifier.weight(1f))
        Row(
            Modifier
                .heightIn(min = 48.dp)
                .clip(RoundedCornerShape(50))
                .background(colors.accentSurface)
                .clickable(enabled = !refreshing, onClick = onRefresh)
                .padding(horizontal = 14.dp, vertical = 10.dp)
                .semantics {
                    contentDescription = "Refresh"
                    role = Role.Button
                },
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (refreshing) {
                CircularProgressIndicator(color = colors.accentText, modifier = Modifier.size(16.dp), strokeWidth = 2.dp)
            } else {
                Icon(Icons.Outlined.Refresh, contentDescription = null, tint = colors.accentText, modifier = Modifier.size(18.dp))
            }
            Spacer(Modifier.width(6.dp))
            Text("Refresh", style = MaterialTheme.typography.labelLarge, color = colors.accentText)
        }
    }
}

// ---- Formatting helpers ----

private val dateFormatter: DateTimeFormatter =
    DateTimeFormatter.ofPattern("d MMM yyyy", Locale.ENGLISH)
private val dateTimeFormatter: DateTimeFormatter =
    DateTimeFormatter.ofPattern("d MMM yyyy, h:mm a", Locale.ENGLISH)
private val timeFormatter: DateTimeFormatter =
    DateTimeFormatter.ofPattern("h:mm a", Locale.ENGLISH)

/** "2026-12-21" -> "21 Dec 2026" (input returned unchanged if unparseable). */
fun formatDate(isoDate: String?): String {
    if (isoDate.isNullOrBlank()) return ""
    return try {
        LocalDate.parse(isoDate.take(10)).format(dateFormatter)
    } catch (e: Exception) {
        isoDate
    }
}

/** ISO datetime with offset -> device-local "24 Dec 2026, 9:00 AM". */
fun formatDateTime(iso: String?): String {
    if (iso.isNullOrBlank()) return ""
    return try {
        Instant.parse(iso).atZone(ZoneId.systemDefault()).format(dateTimeFormatter)
    } catch (e: Exception) {
        try {
            java.time.OffsetDateTime.parse(iso).atZoneSameInstant(ZoneId.systemDefault())
                .format(dateTimeFormatter)
        } catch (e2: Exception) {
            iso
        }
    }
}

fun formatEventWhen(event: CalendarEvent): String {
    val start = try {
        Instant.parse(event.startsAt).atZone(ZoneId.systemDefault())
    } catch (e: Exception) {
        return formatDateTime(event.startsAt)
    }
    return if (event.allDay) {
        start.format(dateFormatter) + " · All day"
    } else {
        start.format(dateFormatter) + " · " + start.format(timeFormatter)
    }
}

fun formatTimestamp(millis: Long): String =
    if (millis <= 0) "an earlier visit"
    else Instant.ofEpochMilli(millis).atZone(ZoneId.systemDefault()).format(dateTimeFormatter)

/** Percentage display that never invents a number: null -> "No data yet". */
fun formatPercent(percentage: Double?): String = when {
    percentage == null -> "No data yet"
    percentage == percentage.toLong().toDouble() -> "${percentage.toLong()}%"
    else -> "%.1f%%".format(percentage)
}

fun attendanceStatusLabel(status: String?): String = when (status) {
    "present" -> "Present"
    "absent" -> "Absent"
    "late" -> "Late"
    "leave" -> "Leave"
    "not_started" -> "Not started"
    "draft" -> "Draft"
    "submitted" -> "Submitted"
    "locked" -> "Locked"
    null -> "Unmarked"
    else -> status.replace('_', ' ').replaceFirstChar { it.uppercase() }
}

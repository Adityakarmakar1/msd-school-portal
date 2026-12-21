package `in`.msdpublicschool.portal.designsystem

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.snap
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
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
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
private fun pressScale(interaction: MutableInteractionSource, target: Float): Float {
    val pressed by interaction.collectIsPressedAsState()
    val reduce = MsdThemeTokens.reduceMotion
    val scale by animateFloatAsState(
        targetValue = if (pressed && !reduce) target else 1f,
        animationSpec = if (reduce) snap() else MsdMotion.springPress(),
        label = "pressScale",
    )
    return scale
}

@Composable
fun MsdPrimaryButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    icon: ImageVector? = null,
) {
    val colors = MsdThemeTokens.colors
    val interaction = remember { MutableInteractionSource() }
    val scale = pressScale(interaction, MsdMotion.pressScale)
    val bg = if (enabled) {
        Brush.linearGradient(listOf(colors.primaryGradientStart, colors.primaryGradientEnd))
    } else {
        Brush.linearGradient(listOf(colors.surfaceSubtle, colors.surfaceSubtle))
    }
    Box(
        modifier = modifier
            .fillMaxWidth()
            .heightIn(min = 52.dp)
            .scale(scale)
            .clip(RoundedCornerShape(MsdRadius.button))
            .background(bg)
            .clickable(interactionSource = interaction, indication = null, enabled = enabled, onClick = onClick)
            .semantics { role = Role.Button; contentDescription = text }
            .padding(horizontal = 16.dp, vertical = 14.dp),
        contentAlignment = Alignment.Center,
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            if (icon != null) {
                Icon(icon, contentDescription = null, tint = if (enabled) colors.onPrimary else colors.textMuted, modifier = Modifier.size(20.dp))
                Spacer(Modifier.width(8.dp))
            }
            Text(
                text,
                style = MaterialTheme.typography.labelLarge,
                color = if (enabled) colors.onPrimary else colors.textMuted,
                textAlign = TextAlign.Center,
            )
        }
    }
}

@Composable
fun MsdSecondaryButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    val colors = MsdThemeTokens.colors
    val interaction = remember { MutableInteractionSource() }
    val scale = pressScale(interaction, MsdMotion.pressScale)
    Box(
        modifier = modifier
            .fillMaxWidth()
            .heightIn(min = 48.dp)
            .scale(scale)
            .clip(RoundedCornerShape(MsdRadius.field))
            .background(colors.accentSurface)
            .border(1.dp, colors.primary.copy(alpha = 0.45f), RoundedCornerShape(MsdRadius.field))
            .clickable(interactionSource = interaction, indication = null, enabled = enabled, onClick = onClick)
            .semantics { role = Role.Button; contentDescription = text }
            .padding(horizontal = 16.dp, vertical = 12.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(text, style = MaterialTheme.typography.labelLarge, color = colors.accentText, textAlign = TextAlign.Center)
    }
}

@Composable
fun MsdField(
    label: String,
    value: String,
    onValueChange: (String) -> Unit,
    modifier: Modifier = Modifier,
    placeholder: String = "",
    error: String? = null,
    helper: String? = null,
    leadingIcon: ImageVector? = null,
    trailing: @Composable (() -> Unit)? = null,
    visualTransformation: VisualTransformation = VisualTransformation.None,
    keyboardOptions: KeyboardOptions = KeyboardOptions.Default,
    singleLine: Boolean = true,
) {
    val colors = MsdThemeTokens.colors
    Column(modifier = modifier.fillMaxWidth()) {
        Text(label, style = MaterialTheme.typography.labelLarge, color = colors.textPrimary)
        Spacer(Modifier.height(8.dp))
        OutlinedTextField(
            value = value,
            onValueChange = onValueChange,
            modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
            placeholder = { Text(placeholder, color = colors.textMuted) },
            leadingIcon = leadingIcon?.let { { Icon(it, contentDescription = null, tint = colors.accentText, modifier = Modifier.size(20.dp)) } },
            trailingIcon = trailing,
            isError = error != null,
            singleLine = singleLine,
            visualTransformation = visualTransformation,
            keyboardOptions = keyboardOptions,
            shape = RoundedCornerShape(MsdRadius.field),
            colors = OutlinedTextFieldDefaults.colors(
                focusedBorderColor = if (error != null) colors.error else colors.focus,
                unfocusedBorderColor = if (error != null) colors.error else colors.interactiveOutline,
                focusedContainerColor = colors.surface,
                unfocusedContainerColor = colors.surface,
                focusedTextColor = colors.textPrimary,
                unfocusedTextColor = colors.textPrimary,
                cursorColor = colors.focus,
            ),
        )
        val note = error ?: helper
        if (note != null) {
            Spacer(Modifier.height(4.dp))
            Text(note, style = MaterialTheme.typography.bodySmall, color = if (error != null) colors.error else colors.textSecondary)
        }
    }
}

@Composable
fun MsdCard(
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null,
    content: @Composable () -> Unit,
) {
    val colors = MsdThemeTokens.colors
    val interaction = remember { MutableInteractionSource() }
    val scale = if (onClick != null) pressScale(interaction, MsdMotion.cardPressScale) else 1f
    var m = modifier
        .fillMaxWidth()
        .scale(scale)
        .shadow(1.dp, RoundedCornerShape(MsdRadius.card))
        .clip(RoundedCornerShape(MsdRadius.card))
        .background(colors.surface)
        .border(1.dp, colors.outline, RoundedCornerShape(MsdRadius.card))
    if (onClick != null) {
        m = m.clickable(interactionSource = interaction, indication = null, onClick = onClick)
    }
    Box(m.padding(MsdSpacing.cardPadding)) { content() }
}

@Composable
fun MsdMetricCard(
    icon: ImageVector,
    label: String,
    value: String,
    modifier: Modifier = Modifier,
    caption: String? = null,
    valueColor: Color? = null,
    onClick: (() -> Unit)? = null,
) {
    val colors = MsdThemeTokens.colors
    val interaction = remember { MutableInteractionSource() }
    val scale = if (onClick != null) pressScale(interaction, MsdMotion.cardPressScale) else 1f
    var m = modifier
        .heightIn(min = 116.dp)
        .scale(scale)
        .shadow(1.dp, RoundedCornerShape(MsdRadius.metricCard))
        .clip(RoundedCornerShape(MsdRadius.metricCard))
        .background(colors.surface)
        .border(1.dp, colors.outline, RoundedCornerShape(MsdRadius.metricCard))
    if (onClick != null) m = m.clickable(interactionSource = interaction, indication = null, onClick = onClick)
    Column(
        m.padding(12.dp).semantics { contentDescription = "$label: $value${caption?.let { ", $it" } ?: ""}" },
        verticalArrangement = Arrangement.Center,
    ) {
        Icon(icon, contentDescription = null, tint = colors.accentText, modifier = Modifier.size(24.dp))
        Spacer(Modifier.height(8.dp))
        Text(label, style = MaterialTheme.typography.bodySmall, color = colors.textSecondary)
        Text(
            value,
            style = MaterialTheme.typography.titleLarge.copy(fontSize = 20.sp, lineHeight = 26.sp),
            color = valueColor ?: colors.textPrimary,
        )
        if (caption != null) {
            Text(caption, style = MaterialTheme.typography.bodySmall, color = colors.textMuted)
        }
    }
}

enum class PillTone { Success, Warning, Error, Info, Accent, Neutral }

@Composable
fun MsdStatusPill(text: String, tone: PillTone = PillTone.Neutral) {
    val colors = MsdThemeTokens.colors
    val (bg, fg) = when (tone) {
        PillTone.Success -> colors.successSurface to colors.successText
        PillTone.Warning -> colors.warningSurface to colors.warningText
        PillTone.Error -> colors.errorSurface to colors.error
        PillTone.Info -> colors.infoSurface to colors.info
        PillTone.Accent -> colors.accentSurface to colors.accentText
        PillTone.Neutral -> colors.surfaceSubtle to colors.textSecondary
    }
    Box(
        Modifier
            .clip(RoundedCornerShape(50))
            .background(bg)
            .padding(horizontal = 8.dp, vertical = 4.dp),
    ) {
        Text(text, style = MaterialTheme.typography.labelMedium, color = fg)
    }
}

@Composable
fun MsdListRow(
    title: String,
    modifier: Modifier = Modifier,
    subtitle: String? = null,
    icon: ImageVector? = null,
    trailingText: String? = null,
    pill: Pair<String, PillTone>? = null,
    showChevron: Boolean = false,
    onClick: (() -> Unit)? = null,
) {
    val colors = MsdThemeTokens.colors
    var m = modifier.fillMaxWidth().heightIn(min = if (subtitle == null) 56.dp else 64.dp)
    if (onClick != null) m = m.clickable(onClick = onClick)
    Row(m.padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        if (icon != null) {
            Box(
                Modifier.size(40.dp).clip(RoundedCornerShape(MsdRadius.field)).background(colors.accentSurface),
                contentAlignment = Alignment.Center,
            ) { Icon(icon, contentDescription = null, tint = colors.accentText, modifier = Modifier.size(20.dp)) }
            Spacer(Modifier.width(12.dp))
        }
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.titleSmall, color = colors.textPrimary)
            if (subtitle != null) {
                Text(subtitle, style = MaterialTheme.typography.bodySmall, color = colors.textSecondary)
            }
        }
        if (pill != null) {
            Spacer(Modifier.width(8.dp)); MsdStatusPill(pill.first, pill.second)
        }
        if (trailingText != null) {
            Spacer(Modifier.width(8.dp))
            Text(trailingText, style = MaterialTheme.typography.titleSmall, color = colors.textPrimary)
        }
        if (showChevron) {
            Spacer(Modifier.width(4.dp))
            Text("›", style = MaterialTheme.typography.titleLarge, color = colors.textMuted)
        }
    }
}

@Composable
fun MsdChip(text: String, selected: Boolean, onClick: () -> Unit, modifier: Modifier = Modifier) {
    val colors = MsdThemeTokens.colors
    Box(
        modifier
            .heightIn(min = 48.dp)
            .clip(RoundedCornerShape(50))
            .background(if (selected) colors.accentSurface else colors.surface)
            .border(1.dp, if (selected) colors.primary else colors.outline, RoundedCornerShape(50))
            .clickable(onClick = onClick)
            .semantics { role = Role.Tab; contentDescription = text }
            .padding(horizontal = 16.dp, vertical = 12.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text,
            style = MaterialTheme.typography.labelLarge,
            color = if (selected) colors.accentText else colors.textSecondary,
            fontWeight = if (selected) FontWeight.Bold else FontWeight.SemiBold,
        )
    }
}

@Composable
fun MsdSectionTitle(text: String, modifier: Modifier = Modifier, actionText: String? = null, onAction: (() -> Unit)? = null) {
    val colors = MsdThemeTokens.colors
    Row(modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(text, style = MaterialTheme.typography.titleMedium, color = colors.textPrimary, modifier = Modifier.weight(1f))
        if (actionText != null && onAction != null) {
            Box(
                Modifier.heightIn(min = 48.dp).clickable(onClick = onAction).padding(horizontal = 8.dp),
                contentAlignment = Alignment.Center,
            ) { Text(actionText, style = MaterialTheme.typography.labelLarge, color = colors.info) }
        }
    }
}

@Composable
fun MsdDemoBadge(text: String = "DEMO · SYNTHETIC DATA") {
    val colors = MsdThemeTokens.colors
    Box(
        Modifier.clip(RoundedCornerShape(50)).background(colors.accentSurface)
            .border(1.dp, colors.primary.copy(alpha = 0.6f), RoundedCornerShape(50))
            .padding(horizontal = 10.dp, vertical = 4.dp),
    ) {
        Text(text, style = MaterialTheme.typography.labelMedium, color = colors.accentText, fontWeight = FontWeight.Bold)
    }
}

@Composable
fun MsdAvatarInitials(name: String, sizeDp: Int = 48) {
    val colors = MsdThemeTokens.colors
    val initials = name.split(" ").filter { it.isNotBlank() && it.first().isLetter() }
        .take(2).joinToString("") { it.first().uppercase() }
    Box(
        Modifier.size(sizeDp.dp).clip(CircleShape).background(colors.accentSurface)
            .border(2.dp, colors.primary.copy(alpha = 0.5f), CircleShape),
        contentAlignment = Alignment.Center,
    ) {
        Text(initials, style = MaterialTheme.typography.titleSmall, color = colors.accentText, fontWeight = FontWeight.Bold)
    }
}

/** Child/class context selector. Selected scope stays visible; tapping opens the switcher. */
@Composable
fun MsdContextSelector(
    label: String,
    title: String,
    subtitle: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = MsdThemeTokens.colors
    Row(
        modifier
            .fillMaxWidth()
            .heightIn(min = 64.dp)
            .clip(RoundedCornerShape(MsdRadius.compactCard))
            .background(colors.accentSurface)
            .border(1.dp, colors.primary.copy(alpha = 0.55f), RoundedCornerShape(MsdRadius.compactCard))
            .clickable(onClick = onClick)
            .semantics { role = Role.Button; contentDescription = "$label: $title, $subtitle. Tap to switch." }
            .padding(12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        MsdAvatarInitials(title, 40)
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text(label, style = MaterialTheme.typography.bodySmall, color = colors.accentText)
            Text(title, style = MaterialTheme.typography.titleSmall, color = colors.textPrimary)
            Text(subtitle, style = MaterialTheme.typography.bodySmall, color = colors.textSecondary)
        }
        Text("Switch ›", style = MaterialTheme.typography.labelLarge, color = colors.accentText)
    }
}

data class MsdNavItem(val label: String, val icon: ImageVector)

/**
 * Floating glass bottom navigation (UI spec §2.2/§4).
 * Glass = translucent tint + highlight + stroke over a safe backdrop.
 * When glass is disabled (reduced effects / low-end fallback) the same geometry
 * renders fully opaque. Protected content is never sampled into the surface.
 */
@Composable
fun MsdGlassBottomNav(
    items: List<MsdNavItem>,
    selectedIndex: Int,
    onSelect: (Int) -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = MsdThemeTokens.colors
    val glass = MsdThemeTokens.glassEnabled
    val reduce = MsdThemeTokens.reduceMotion
    val tint = when {
        !glass -> colors.surface
        colors.isDark -> colors.surface.copy(alpha = 0.88f)
        else -> colors.surface.copy(alpha = 0.84f)
    }
    val stroke = if (glass) Color.White.copy(alpha = if (colors.isDark) 0.10f else 0.45f) else colors.outline
    Box(
        modifier
            .fillMaxWidth()
            .padding(horizontal = 12.dp)
            .shadow(6.dp, RoundedCornerShape(MsdRadius.nav))
            .clip(RoundedCornerShape(MsdRadius.nav))
            .background(tint)
            .border(1.dp, stroke, RoundedCornerShape(MsdRadius.nav))
            .padding(horizontal = 8.dp, vertical = 6.dp),
    ) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
            items.forEachIndexed { index, item ->
                val selected = index == selectedIndex
                val iconScale by animateFloatAsState(
                    targetValue = if (selected && !reduce) 1.04f else 1f,
                    animationSpec = if (reduce) snap() else MsdMotion.springSelection(),
                    label = "navIconScale",
                )
                Column(
                    Modifier
                        .weight(1f)
                        .heightIn(min = 56.dp)
                        .clip(RoundedCornerShape(24.dp))
                        .background(if (selected) colors.accentSurface else Color.Transparent)
                        .clickable { onSelect(index) }
                        .semantics { role = Role.Tab; contentDescription = item.label }
                        .padding(vertical = 6.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.Center,
                ) {
                    Icon(
                        item.icon,
                        contentDescription = null,
                        tint = if (selected) colors.accentText else colors.textSecondary,
                        modifier = Modifier.size(24.dp).scale(iconScale),
                    )
                    Spacer(Modifier.height(4.dp))
                    Text(
                        item.label,
                        style = MaterialTheme.typography.labelMedium,
                        color = if (selected) colors.accentText else colors.textSecondary,
                        fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium,
                    )
                }
            }
        }
    }
}

/** Attendance ring: number is visible immediately; arc draws once unless reduced motion. */
@Composable
fun MsdAttendanceRing(
    percent: Int,
    modifier: Modifier = Modifier,
    caption: String = "Present",
) {
    val colors = MsdThemeTokens.colors
    val reduce = MsdThemeTokens.reduceMotion
    var started by remember { mutableStateOf(false) }
    LaunchedEffect(percent) { started = true }
    val fraction by animateFloatAsState(
        targetValue = if (started) percent.coerceIn(0, 100) / 100f else 0f,
        animationSpec = if (reduce) snap() else MsdMotion.ring(),
        label = "attendanceRing",
    )
    Box(modifier.size(132.dp).semantics { contentDescription = "Attendance $percent percent $caption" }, contentAlignment = Alignment.Center) {
        Canvas(Modifier.size(132.dp)) {
            val stroke = 10.dp.toPx()
            val inset = stroke / 2
            val arcSize = Size(size.width - stroke, size.height - stroke)
            drawArc(
                color = colors.surfaceSubtle,
                startAngle = -90f, sweepAngle = 360f, useCenter = false,
                topLeft = Offset(inset, inset), size = arcSize,
                style = Stroke(width = stroke, cap = StrokeCap.Round),
            )
            drawArc(
                color = colors.success,
                startAngle = -90f, sweepAngle = 360f * fraction, useCenter = false,
                topLeft = Offset(inset, inset), size = arcSize,
                style = Stroke(width = stroke, cap = StrokeCap.Round),
            )
        }
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text("$percent%", style = MaterialTheme.typography.displayMedium, color = colors.textPrimary)
            Text(caption, style = MaterialTheme.typography.bodySmall, color = colors.textSecondary)
        }
    }
}

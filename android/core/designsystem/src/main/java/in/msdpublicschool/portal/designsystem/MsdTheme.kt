package `in`.msdpublicschool.portal.designsystem

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

val LocalMsdColors = staticCompositionLocalOf { MsdLightColors }
val LocalReduceMotion = staticCompositionLocalOf { false }
val LocalGlassEnabled = staticCompositionLocalOf { true }

/** Roboto (system) with token type scale. Numeric text uses tabular figures where set. */
val MsdTypography = Typography(
    displayMedium = TextStyle(fontFamily = FontFamily.Default, fontSize = 32.sp, lineHeight = 38.sp, fontWeight = FontWeight.Bold),
    headlineMedium = TextStyle(fontFamily = FontFamily.Default, fontSize = 26.sp, lineHeight = 32.sp, fontWeight = FontWeight.Bold),
    titleLarge = TextStyle(fontFamily = FontFamily.Default, fontSize = 22.sp, lineHeight = 28.sp, fontWeight = FontWeight.Bold),
    titleMedium = TextStyle(fontFamily = FontFamily.Default, fontSize = 18.sp, lineHeight = 24.sp, fontWeight = FontWeight.SemiBold),
    titleSmall = TextStyle(fontFamily = FontFamily.Default, fontSize = 16.sp, lineHeight = 22.sp, fontWeight = FontWeight.SemiBold),
    bodyLarge = TextStyle(fontFamily = FontFamily.Default, fontSize = 16.sp, lineHeight = 24.sp),
    bodyMedium = TextStyle(fontFamily = FontFamily.Default, fontSize = 14.sp, lineHeight = 20.sp),
    labelLarge = TextStyle(fontFamily = FontFamily.Default, fontSize = 14.sp, lineHeight = 20.sp, fontWeight = FontWeight.SemiBold),
    labelMedium = TextStyle(fontFamily = FontFamily.Default, fontSize = 12.sp, lineHeight = 16.sp, fontWeight = FontWeight.Medium),
    bodySmall = TextStyle(fontFamily = FontFamily.Default, fontSize = 12.sp, lineHeight = 16.sp),
)

@Composable
fun MsdTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    reduceMotion: Boolean = false,
    glassEnabled: Boolean = true,
    content: @Composable () -> Unit,
) {
    val colors = if (darkTheme) MsdDarkColors else MsdLightColors
    val scheme = if (darkTheme) {
        darkColorScheme(
            primary = colors.primary, onPrimary = colors.onPrimary,
            background = colors.background, onBackground = colors.textPrimary,
            surface = colors.surface, onSurface = colors.textPrimary,
            surfaceVariant = colors.surfaceSubtle, onSurfaceVariant = colors.textSecondary,
            outline = colors.outline, error = colors.error,
        )
    } else {
        lightColorScheme(
            primary = colors.primary, onPrimary = colors.onPrimary,
            background = colors.background, onBackground = colors.textPrimary,
            surface = colors.surface, onSurface = colors.textPrimary,
            surfaceVariant = colors.surfaceSubtle, onSurfaceVariant = colors.textSecondary,
            outline = colors.outline, error = colors.error,
        )
    }
    CompositionLocalProvider(
        LocalMsdColors provides colors,
        LocalReduceMotion provides reduceMotion,
        LocalGlassEnabled provides glassEnabled,
    ) {
        MaterialTheme(colorScheme = scheme, typography = MsdTypography, content = content)
    }
}

object MsdThemeTokens {
    val colors: MsdColors
        @Composable get() = LocalMsdColors.current
    val reduceMotion: Boolean
        @Composable get() = LocalReduceMotion.current
    val glassEnabled: Boolean
        @Composable get() = LocalGlassEnabled.current
}

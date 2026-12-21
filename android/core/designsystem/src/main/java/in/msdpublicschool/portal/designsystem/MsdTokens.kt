package `in`.msdpublicschool.portal.designsystem

import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.SpringSpec
import androidx.compose.animation.core.TweenSpec
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

/**
 * Typed design tokens mapped 1:1 from design/MSD_Android_Design_Tokens.json (v1.0).
 * Screens must use these semantic tokens only — no screen-local hex colours.
 * Parity is enforced by TokenParityTest.
 */
data class MsdColors(
    val background: Color,
    val surface: Color,
    val surfaceSubtle: Color,
    val surfaceRaised: Color,
    val header: Color,
    val headerDeep: Color,
    val headerText: Color,
    val headerMuted: Color,
    val textPrimary: Color,
    val textSecondary: Color,
    val textMuted: Color,
    val outline: Color,
    val interactiveOutline: Color,
    val primary: Color,
    val primaryGradientStart: Color,
    val primaryGradientEnd: Color,
    val onPrimary: Color,
    val accentText: Color,
    val accentSurface: Color,
    val success: Color,
    val successText: Color,
    val successSurface: Color,
    val warning: Color,
    val warningText: Color,
    val warningSurface: Color,
    val error: Color,
    val errorSurface: Color,
    val info: Color,
    val infoSurface: Color,
    val focus: Color,
    val scrim: Color,
    val isDark: Boolean,
)

val MsdLightColors = MsdColors(
    background = Color(0xFFF5F7FA),
    surface = Color(0xFFFFFFFF),
    surfaceSubtle = Color(0xFFF0F3F7),
    surfaceRaised = Color(0xFFFFFFFF),
    header = Color(0xFF102A42),
    headerDeep = Color(0xFF0B1F33),
    headerText = Color(0xFFFFFFFF),
    headerMuted = Color(0xFFD4E1EE),
    textPrimary = Color(0xFF162234),
    textSecondary = Color(0xFF526174),
    textMuted = Color(0xFF5C6D80),
    outline = Color(0xFFE1E6ED),
    interactiveOutline = Color(0xFF7A899B),
    primary = Color(0xFFD89A15),
    primaryGradientStart = Color(0xFFF4BA35),
    primaryGradientEnd = Color(0xFFD89A15),
    onPrimary = Color(0xFF18212D),
    accentText = Color(0xFF8A5900),
    accentSurface = Color(0xFFFFF3D3),
    success = Color(0xFF26834D),
    successText = Color(0xFF17633A),
    successSurface = Color(0xFFE5F6EA),
    warning = Color(0xFFAD6500),
    warningText = Color(0xFF794600),
    warningSurface = Color(0xFFFFF3D3),
    error = Color(0xFFB42318),
    errorSurface = Color(0xFFFDE8E7),
    info = Color(0xFF245E9B),
    infoSurface = Color(0xFFE5F0FC),
    focus = Color(0xFF245E9B),
    scrim = Color(0xFF081523),
    isDark = false,
)

val MsdDarkColors = MsdColors(
    background = Color(0xFF0B1623),
    surface = Color(0xFF142435),
    surfaceSubtle = Color(0xFF1A2D40),
    surfaceRaised = Color(0xFF20364A),
    header = Color(0xFF0B1F33),
    headerDeep = Color(0xFF071522),
    headerText = Color(0xFFFFFFFF),
    headerMuted = Color(0xFFD4E1EE),
    textPrimary = Color(0xFFF0F4F8),
    textSecondary = Color(0xFFB5C4D3),
    textMuted = Color(0xFFA5B6C8),
    outline = Color(0xFF2E4357),
    interactiveOutline = Color(0xFF8196AB),
    primary = Color(0xFFF2B43E),
    primaryGradientStart = Color(0xFFFFD269),
    primaryGradientEnd = Color(0xFFE5A329),
    onPrimary = Color(0xFF18212D),
    accentText = Color(0xFFFFD17A),
    accentSurface = Color(0xFF3C2D16),
    success = Color(0xFF76D39A),
    successText = Color(0xFFA2E8B9),
    successSurface = Color(0xFF173A2B),
    warning = Color(0xFFFFD17A),
    warningText = Color(0xFFFFE0A0),
    warningSurface = Color(0xFF3C2D16),
    error = Color(0xFFFFB4AB),
    errorSurface = Color(0xFF4B2325),
    info = Color(0xFFA6CCFF),
    infoSurface = Color(0xFF193654),
    focus = Color(0xFFA6CCFF),
    scrim = Color(0xFF000000),
    isDark = true,
)

object MsdSpacing {
    val x0: Dp = 0.dp
    val x4: Dp = 4.dp
    val x8: Dp = 8.dp
    val x12: Dp = 12.dp
    val x16: Dp = 16.dp
    val x20: Dp = 20.dp
    val x24: Dp = 24.dp
    val x32: Dp = 32.dp
    val x40: Dp = 40.dp
    val x48: Dp = 48.dp
    val x64: Dp = 64.dp
    val gutter: Dp = 16.dp
    val sectionGap: Dp = 20.dp
    val cardGap: Dp = 12.dp
    val cardPadding: Dp = 16.dp
    val touchTargetMin: Dp = 48.dp
}

object MsdRadius {
    val small: Dp = 8.dp
    val field: Dp = 12.dp
    val button: Dp = 14.dp
    val compactCard: Dp = 16.dp
    val metricCard: Dp = 18.dp
    val card: Dp = 20.dp
    val heroCard: Dp = 24.dp
    val sheet: Dp = 28.dp
    val nav: Dp = 32.dp
}

/** Motion tokens from the JSON: tweens in ms, springs as damping/stiffness. */
object MsdMotion {
    private val standardEasing = CubicBezierEasing(0.2f, 0f, 0f, 1f)
    private val enterEasing = CubicBezierEasing(0.16f, 1f, 0.3f, 1f)
    private val exitEasing = CubicBezierEasing(0.4f, 0f, 1f, 1f)

    fun <T> quick(): TweenSpec<T> = tween(120, easing = standardEasing)
    fun <T> micro(): TweenSpec<T> = tween(160, easing = standardEasing)
    fun <T> standard(): TweenSpec<T> = tween(280, easing = standardEasing)
    fun <T> enter(): TweenSpec<T> = tween(320, easing = enterEasing)
    fun <T> exit(): TweenSpec<T> = tween(240, easing = exitEasing)
    fun <T> ring(): TweenSpec<T> = tween(520, easing = standardEasing)
    fun <T> reducedFade(): TweenSpec<T> = tween(100)

    fun <T> springPress(): SpringSpec<T> = spring(dampingRatio = 0.78f, stiffness = 650f)
    fun <T> springSelection(): SpringSpec<T> = spring(dampingRatio = 0.82f, stiffness = 420f)
    fun <T> springCard(): SpringSpec<T> = spring(dampingRatio = 0.78f, stiffness = 280f)
    fun <T> springSheet(): SpringSpec<T> = spring(dampingRatio = 0.86f, stiffness = 340f)
    fun <T> springNoOvershoot(): SpringSpec<T> = spring(dampingRatio = 1.0f, stiffness = 500f)

    const val pressScale = 0.97f
    const val cardPressScale = 0.985f
}

package `in`.msdpublicschool.portal.designsystem

import androidx.compose.ui.graphics.Color
import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * Token parity with design/MSD_Android_Design_Tokens.json v1.0.
 * If a token value changes in the JSON, this test must be updated with it.
 */
class TokenParityTest {

    @Test
    fun `light colours match design tokens`() {
        assertEquals(Color(0xFFF5F7FA), MsdLightColors.background)
        assertEquals(Color(0xFF102A42), MsdLightColors.header)
        assertEquals(Color(0xFF0B1F33), MsdLightColors.headerDeep)
        assertEquals(Color(0xFF162234), MsdLightColors.textPrimary)
        assertEquals(Color(0xFF526174), MsdLightColors.textSecondary)
        assertEquals(Color(0xFFE1E6ED), MsdLightColors.outline)
        assertEquals(Color(0xFFD89A15), MsdLightColors.primary)
        assertEquals(Color(0xFFF4BA35), MsdLightColors.primaryGradientStart)
        assertEquals(Color(0xFF18212D), MsdLightColors.onPrimary)
        assertEquals(Color(0xFF8A5900), MsdLightColors.accentText)
        assertEquals(Color(0xFFFFF3D3), MsdLightColors.accentSurface)
        assertEquals(Color(0xFF26834D), MsdLightColors.success)
        assertEquals(Color(0xFFB42318), MsdLightColors.error)
    }

    @Test
    fun `dark colours match design tokens`() {
        assertEquals(Color(0xFF0B1623), MsdDarkColors.background)
        assertEquals(Color(0xFF142435), MsdDarkColors.surface)
        assertEquals(Color(0xFF0B1F33), MsdDarkColors.header)
        assertEquals(Color(0xFFF0F4F8), MsdDarkColors.textPrimary)
        assertEquals(Color(0xFFF2B43E), MsdDarkColors.primary)
        assertEquals(Color(0xFFFFD17A), MsdDarkColors.accentText)
        assertEquals(Color(0xFF3C2D16), MsdDarkColors.accentSurface)
    }

    @Test
    fun `motion press scales match design tokens`() {
        assertEquals(0.97f, MsdMotion.pressScale)
        assertEquals(0.985f, MsdMotion.cardPressScale)
    }
}

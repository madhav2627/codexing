package com.codexing.app.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

val CanvasDark = Color(0xFF09090B)
val SurfaceDark = Color(0xFF111113)
val ElevatedDark = Color(0xFF18181B)
val SubtleDark = Color(0xFF27272A)
val AccentBlue = Color(0xFF3B82F6)
val AccentBlueSubtle = Color(0x243B82F6)
val InkPrimary = Color(0xFFFAFAFA)
val InkMuted = Color(0xFFA1A1AA)
val InkFaint = Color(0xFF71717A)
val BorderLine = Color(0xFF27272A)
val SuccessGreen = Color(0xFF10B981)
val DangerRed = Color(0xFFEF4444)

private val CodexingDarkScheme = darkColorScheme(
    primary = AccentBlue,
    onPrimary = Color.White,
    primaryContainer = AccentBlueSubtle,
    onPrimaryContainer = InkPrimary,
    secondary = InkMuted,
    onSecondary = CanvasDark,
    background = CanvasDark,
    onBackground = InkPrimary,
    surface = SurfaceDark,
    onSurface = InkPrimary,
    surfaceVariant = ElevatedDark,
    onSurfaceVariant = InkMuted,
    outline = BorderLine,
    error = DangerRed,
    onError = Color.White,
)

private val CodexingTypography = Typography(
    titleMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 16.sp,
        lineHeight = 22.sp,
    ),
    bodyMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 14.sp,
        lineHeight = 20.sp,
    ),
    labelSmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Medium,
        fontSize = 11.sp,
        lineHeight = 14.sp,
    ),
)

@Composable
fun CodexingTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = CodexingDarkScheme,
        typography = CodexingTypography,
        content = content,
    )
}

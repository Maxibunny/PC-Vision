package com.example.pc_vision.ui.screens

import androidx.compose.runtime.Immutable
import androidx.compose.ui.graphics.Color

/** Палитра, модели категорий и состояния экрана. Единый источник для UI. */
internal val ScreenBgTop = Color(0xFFFAFAFF)
internal val ScreenBgBottom = Color(0xFFF3F5FF)
internal val TextPrimary = Color(0xFF12152D)
internal val TextSecondary = Color(0xFF74798B)
internal val Accent = Color(0xFF6651F2)
internal val CardWhite = Color(0xFFFFFFFF)
internal val SoftBorder = Color(0xFFE8EAF5)
internal val SoftPurple = Color(0xFFF0EDFF)
internal val SoftOrange = Color(0xFFFFF2E2)
internal val SoftGreen = Color(0xFFEAF8EE)
internal val SoftGray = Color(0xFFF3F4F8)
internal val SoftPink = Color(0xFFFFEBF5)
internal val SoftBlue = Color(0xFFEAF3FF)
internal val ErrorSoft = Color(0xFFFFECEC)
internal val ErrorText = Color(0xFFD93025)

internal enum class VisionScreenStep {
    Main,
    Methods,
    GrayscaleWeightedSetup,
    GrayscaleAverageSetup,
    LinearContrastSetup,
    GammaCorrectionSetup,
    BlurSetup,
    GrayWorldSetup,
    ColorCorrectionSetup,
    Result,
    History,
    Batch,
    AiChat,
    DynamicSetup,
    ServerProjects
}

internal enum class ResultViewMode {
    Processed,
    Original,
    Compare
}

internal enum class ColorEditTarget {
    Source,
    Target
}

@Immutable
internal data class DesignMethod(
    val key: String,
    val title: String,
    val description: String,
    val icon: String,
    val tint: Color,
    val bg: Color
)

@Immutable
internal data class DesignMethodGroup(
    val title: String,
    val subtitle: String,
    val icon: String,
    val tint: Color,
    val bg: Color,
    val methods: List<DesignMethod>
)

internal data class ColorPairState(
    val sourceHex: String,
    val targetHex: String
)

internal data class PickerColorState(
    val hue: Float,
    val saturation: Float,
    val value: Float,
    val alpha: Float
)


package com.example.pc_vision.ui.screens

import android.graphics.Bitmap
import androidx.compose.foundation.layout.*
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.IntSize
import kotlin.math.min
import kotlin.math.roundToInt

/** Форматирование чисел, цветов и генерация палитр. */
internal fun parseSliderValue(value: String, default: Float): Float {
    return value.replace(',', '.').toFloatOrNull() ?: default
}

internal fun formatSliderValue(value: Float, decimals: Int): String {
    return if (decimals <= 0) {
        value.roundToInt().toString()
    } else {
        "% .${decimals}f".replace(" ", "").format(value)
    }
}

internal fun parseInitialColorState(hex: String): PickerColorState {
    return try {
        val normalized = normalizeHexWithAlpha(hex)
        val colorInt = android.graphics.Color.parseColor(normalized)
        val hsv = FloatArray(3)
        android.graphics.Color.colorToHSV(colorInt, hsv)
        PickerColorState(
            hue = hsv[0],
            saturation = hsv[1],
            value = hsv[2],
            alpha = android.graphics.Color.alpha(colorInt) / 255f
        )
    } catch (_: Exception) {
        PickerColorState(hue = 0f, saturation = 0f, value = 0.5f, alpha = 1f)
    }
}

internal fun adjustedHsvToHex(
    hue: Float,
    saturation: Float,
    value: Float,
    alpha: Float,
    brightness: Float,
    contrast: Float,
    saturationBoost: Float
): String {
    val finalSaturation = (saturation + saturationBoost).coerceIn(0f, 1f)
    val baseColor = android.graphics.Color.HSVToColor(
        floatArrayOf(hue.coerceIn(0f, 360f), finalSaturation, value.coerceIn(0f, 1f))
    )

    var r = android.graphics.Color.red(baseColor).toFloat()
    var g = android.graphics.Color.green(baseColor).toFloat()
    var b = android.graphics.Color.blue(baseColor).toFloat()

    r = applyBrightnessContrast(r, brightness, contrast)
    g = applyBrightnessContrast(g, brightness, contrast)
    b = applyBrightnessContrast(b, brightness, contrast)

    val a = (alpha.coerceIn(0f, 1f) * 255f).roundToInt()

    return String.format(
        "#%02X%02X%02X%02X",
        a,
        r.roundToInt().coerceIn(0, 255),
        g.roundToInt().coerceIn(0, 255),
        b.roundToInt().coerceIn(0, 255)
    )
}

private fun applyBrightnessContrast(channel: Float, brightness: Float, contrast: Float): Float {
    var result = channel
    result += brightness.coerceIn(-1f, 1f) * 255f
    val contrastFactor = 1f + contrast.coerceIn(-1f, 1f)
    result = ((result - 128f) * contrastFactor) + 128f
    return result.coerceIn(0f, 255f)
}

internal fun normalizeHexWithAlpha(hex: String): String {
    val clean = hex.trim().removePrefix("#")
    return when (clean.length) {
        6 -> "#FF${clean.uppercase()}"
        8 -> "#${clean.uppercase()}"
        else -> "#FF808080"
    }
}

internal fun isValidHexColorWithAlpha(hex: String): Boolean {
    val clean = hex.trim().removePrefix("#")
    val correctLength = clean.length == 6 || clean.length == 8
    val onlyHex = clean.all { it in '0'..'9' || it in 'a'..'f' || it in 'A'..'F' }
    return correctLength && onlyHex
}

internal fun normalizeHex(hex: String): String {
    val clean = hex.trim().removePrefix("#")
    return when (clean.length) {
        6 -> "#${clean.uppercase()}"
        8 -> "#${clean.takeLast(6).uppercase()}"
        else -> "#808080"
    }
}

internal fun parseComposeColor(hex: String): Color {
    return try {
        Color(android.graphics.Color.parseColor(normalizeHexWithAlpha(hex)))
    } catch (_: Exception) {
        SoftGray
    }
}

private fun rgbToHex(r: Int, g: Int, b: Int): String {
    return String.format("#%02X%02X%02X", r.coerceIn(0, 255), g.coerceIn(0, 255), b.coerceIn(0, 255))
}

internal fun createSaturationValueBitmap(width: Int, height: Int, hue: Float): Bitmap {
    val safeWidth = width.coerceAtLeast(1)
    val safeHeight = height.coerceAtLeast(1)
    val bitmap = Bitmap.createBitmap(safeWidth, safeHeight, Bitmap.Config.ARGB_8888)

    for (y in 0 until safeHeight) {
        val value = 1f - y.toFloat() / (safeHeight - 1).coerceAtLeast(1).toFloat()
        for (x in 0 until safeWidth) {
            val saturation = x.toFloat() / (safeWidth - 1).coerceAtLeast(1).toFloat()
            val color = android.graphics.Color.HSVToColor(
                floatArrayOf(hue.coerceIn(0f, 360f), saturation.coerceIn(0f, 1f), value.coerceIn(0f, 1f))
            )
            bitmap.setPixel(x, y, color)
        }
    }
    return bitmap
}

internal fun createHueSliderBitmap(width: Int, height: Int): Bitmap {
    val safeWidth = width.coerceAtLeast(1)
    val safeHeight = height.coerceAtLeast(1)
    val bitmap = Bitmap.createBitmap(safeWidth, safeHeight, Bitmap.Config.ARGB_8888)

    for (x in 0 until safeWidth) {
        val hue = x.toFloat() / (safeWidth - 1).coerceAtLeast(1).toFloat() * 360f
        val color = android.graphics.Color.HSVToColor(floatArrayOf(hue, 1f, 1f))
        for (y in 0 until safeHeight) {
            bitmap.setPixel(x, y, color)
        }
    }
    return bitmap
}

internal fun pickHexFromBitmap(bitmap: Bitmap, offset: Offset, containerSize: IntSize,
                              sampleRadius: Int = 0): String? {
    if (containerSize.width <= 0 || containerSize.height <= 0) return null
    if (bitmap.width <= 0 || bitmap.height <= 0) return null

    val scale = min(
        containerSize.width.toFloat() / bitmap.width.toFloat(),
        containerSize.height.toFloat() / bitmap.height.toFloat()
    )

    val drawnWidth = bitmap.width * scale
    val drawnHeight = bitmap.height * scale

    val left = (containerSize.width - drawnWidth) / 2f
    val top = (containerSize.height - drawnHeight) / 2f

    val imageX = offset.x - left
    val imageY = offset.y - top

    if (imageX < 0f || imageY < 0f || imageX > drawnWidth || imageY > drawnHeight) return null

    val pixelX = (imageX / scale).roundToInt().coerceIn(0, bitmap.width - 1)
    val pixelY = (imageY / scale).roundToInt().coerceIn(0, bitmap.height - 1)
    if (sampleRadius <= 0) {
        val pixel = bitmap.getPixel(pixelX, pixelY)
        return rgbToHex(android.graphics.Color.red(pixel),
            android.graphics.Color.green(pixel), android.graphics.Color.blue(pixel))
    }
    // The WB eyedropper samples a 5×5 region, rejecting transparent pixels
    // and using per-channel medians for better tolerance to sensor noise.
    val reds = mutableListOf<Int>()
    val greens = mutableListOf<Int>()
    val blues = mutableListOf<Int>()
    val radius = sampleRadius.coerceIn(0, 5)
    for (y in (pixelY - radius).coerceAtLeast(0)..(pixelY + radius).coerceAtMost(bitmap.height - 1)) {
        for (x in (pixelX - radius).coerceAtLeast(0)..(pixelX + radius).coerceAtMost(bitmap.width - 1)) {
            val px = bitmap.getPixel(x, y)
            if (android.graphics.Color.alpha(px) < 128) continue
            reds.add(android.graphics.Color.red(px))
            greens.add(android.graphics.Color.green(px))
            blues.add(android.graphics.Color.blue(px))
        }
    }
    if (reds.isEmpty()) return null
    reds.sort(); greens.sort(); blues.sort()
    return rgbToHex(reds[reds.size / 2], greens[greens.size / 2], blues[blues.size / 2])
}

package com.example.pc_vision.ui.screens

import kotlin.math.min

/** Normalized coordinates allow preview downsampling while preserving source coordinates. */
internal data class ImagePercentPoint(val x: Float, val y: Float)

/** Returns null for padding around ContentScale.Fit image. */
internal fun imagePointFromTouch(
    touchX: Float, touchY: Float,
    viewWidth: Float, viewHeight: Float,
    imageWidth: Int, imageHeight: Int
): ImagePercentPoint? {
    if (viewWidth <= 0f || viewHeight <= 0f || imageWidth <= 0 || imageHeight <= 0) return null
    val scale = min(viewWidth / imageWidth, viewHeight / imageHeight)
    val shownW = imageWidth * scale
    val shownH = imageHeight * scale
    val left = (viewWidth - shownW) / 2f
    val top = (viewHeight - shownH) / 2f
    if (touchX < left || touchY < top || touchX > left + shownW || touchY > top + shownH) return null
    return ImagePercentPoint(
        ((touchX - left) / shownW * 100f).coerceIn(0f, 100f),
        ((touchY - top) / shownH * 100f).coerceIn(0f, 100f)
    )
}

internal fun imagePointToView(
    point: ImagePercentPoint,
    viewWidth: Float, viewHeight: Float,
    imageWidth: Int, imageHeight: Int
): Pair<Float, Float> {
    val scale = min(viewWidth / imageWidth, viewHeight / imageHeight)
    val shownW = imageWidth * scale
    val shownH = imageHeight * scale
    return Pair((viewWidth - shownW) / 2f + point.x / 100f * shownW,
                (viewHeight - shownH) / 2f + point.y / 100f * shownH)
}

/** FFT output is fftshifted: 50%/50% is zero, each edge is Nyquist.
 * The frequency Y axis grows downwards, as does the FFT row index.
 */
internal fun spectrumPeakToNotch(point: ImagePercentPoint): Pair<Float, Float>? {
    val fx = ((point.x - 50f) * 2f)
    val fy = ((point.y - 50f) * 2f)
    if (!fx.isFinite() || !fy.isFinite()) return null
    if (kotlin.math.abs(fx) > 90f || kotlin.math.abs(fy) > 90f) return null
    if (fx * fx + fy * fy < 25f) return null
    // Prevent non-reproducible long decimal parameters in the dynamic form.
    return Pair(kotlin.math.round(fx * 10f) / 10f,
                kotlin.math.round(fy * 10f) / 10f)
}

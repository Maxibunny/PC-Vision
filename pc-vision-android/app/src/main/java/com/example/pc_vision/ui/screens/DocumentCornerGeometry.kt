package com.example.pc_vision.ui.screens

/** Pure Kotlin check: TL,TR,BR,BL, no crossings or tiny/degenerate pages. */
internal fun validDocumentCornerPolygon(c: List<Float>): Boolean {
    if (c.size != 8 || c.any { !it.isFinite() || it < 0f || it > 100f }) return false
    val p = (0..3).map { Pair(c[2 * it].toDouble(), c[2 * it + 1].toDouble()) }
    var twiceArea = 0.0
    for (i in 0..3) {
        val a = p[i]
        val b = p[(i + 1) % 4]
        val d = p[(i + 2) % 4]
        twiceArea += a.first * b.second - b.first * a.second
        // Cross product positive for clockwise photo-space TL -> TR -> BR -> BL.
        val cross = (b.first - a.first) * (d.second - b.second) -
            (b.second - a.second) * (d.first - b.first)
        if (cross <= 0.01) return false
        if (kotlin.math.hypot(b.first - a.first, b.second - a.second) < 2.0) return false
    }
    return twiceArea > 80.0 // 40 square percent-points: reject accidental micro-crops.
}

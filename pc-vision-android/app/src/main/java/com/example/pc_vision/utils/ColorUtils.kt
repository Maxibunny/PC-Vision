package com.example.pc_vision.utils

import android.graphics.Color

fun rgbToHex(r: Int, g: Int, b: Int, a: Int = 255): String {
    return if (a == 255) {
        String.format("#%02X%02X%02X", r, g, b)
    } else {
        String.format("#%02X%02X%02X%02X", r, g, b, a)
    }
}

fun hexToRgb(hex: String): Triple<Int, Int, Int> {
    val color = Color.parseColor(hex)
    return Triple(
        Color.red(color),
        Color.green(color),
        Color.blue(color)
    )
}
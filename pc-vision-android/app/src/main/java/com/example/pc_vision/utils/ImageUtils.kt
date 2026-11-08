package com.example.pc_vision.utils

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.util.Base64

fun decodeBase64Image(dataUrl: String?): Bitmap? {
    if (dataUrl.isNullOrBlank()) return null

    val base64Part = dataUrl.substringAfter("base64,", "")
    if (base64Part.isBlank()) return null

    return try {
        val decodedBytes = Base64.decode(base64Part, Base64.DEFAULT)
        BitmapFactory.decodeByteArray(decodedBytes, 0, decodedBytes.size)
    } catch (e: Exception) {
        null
    }
}
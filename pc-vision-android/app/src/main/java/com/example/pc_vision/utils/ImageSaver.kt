package com.example.pc_vision.utils

import android.content.ContentValues
import android.content.Context
import android.graphics.Bitmap
import android.media.MediaScannerConnection
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import java.io.File
import java.io.FileOutputStream

/** Экспорт изображения: PNG для прозрачности, JPEG для обычных результатов. */
object ImageSaver {
    fun saveBitmapToGallery(
        context: Context,
        bitmap: Bitmap,
        displayName: String = "pc_vision_${System.currentTimeMillis()}.jpg",
        preserveAlpha: Boolean = false
    ): Boolean = try {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            saveMediaStore(context, bitmap, displayName, preserveAlpha)
        } else {
            saveLegacy(context, bitmap, displayName, preserveAlpha)
        }
    } catch (_: Exception) {
        false
    }

    private fun saveMediaStore(
        context: Context, bitmap: Bitmap, name: String, preserveAlpha: Boolean
    ): Boolean {
        val mime = if (preserveAlpha) "image/png" else "image/jpeg"
        val format = if (preserveAlpha) Bitmap.CompressFormat.PNG else Bitmap.CompressFormat.JPEG
        val resolver = context.contentResolver
        val values = ContentValues().apply {
            put(MediaStore.Images.Media.DISPLAY_NAME, name)
            put(MediaStore.Images.Media.MIME_TYPE, mime)
            put(MediaStore.Images.Media.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/PC Vision")
            put(MediaStore.Images.Media.IS_PENDING, 1)
        }
        val uri = resolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values) ?: return false
        var completed = false
        try {
            resolver.openOutputStream(uri)?.use { stream ->
                if (!bitmap.compress(format, if (preserveAlpha) 100 else 95, stream)) return false
                stream.flush()
            } ?: return false
            val doneValues = ContentValues().apply { put(MediaStore.Images.Media.IS_PENDING, 0) }
            completed = resolver.update(uri, doneValues, null, null) > 0
            return completed
        } finally {
            if (!completed) resolver.delete(uri, null, null)
        }
    }

    @Suppress("DEPRECATION")
    private fun saveLegacy(
        context: Context, bitmap: Bitmap, name: String, preserveAlpha: Boolean
    ): Boolean {
        val format = if (preserveAlpha) Bitmap.CompressFormat.PNG else Bitmap.CompressFormat.JPEG
        val mime = if (preserveAlpha) "image/png" else "image/jpeg"
        val picturesDir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_PICTURES)
        val folder = File(picturesDir, "PC Vision")
        if (!folder.exists() && !folder.mkdirs()) return false
        val output = File(folder, name)
        var completed = false
        try {
            FileOutputStream(output).use { stream ->
                if (!bitmap.compress(format, if (preserveAlpha) 100 else 95, stream)) return false
                stream.flush()
            }
            completed = true
            MediaScannerConnection.scanFile(context, arrayOf(output.absolutePath), arrayOf(mime), null)
            return true
        } finally {
            if (!completed) output.delete()
        }
    }
}

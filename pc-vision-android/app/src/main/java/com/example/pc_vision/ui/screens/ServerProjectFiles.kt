package com.example.pc_vision.ui.screens

import android.content.Context
import android.net.Uri
import com.example.pc_vision.network.ProjectPipelineApi
import com.example.pc_vision.network.ProjectVersionDto
import com.example.pc_vision.network.PhotoProjectDto
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.RequestBody.Companion.asRequestBody
import java.io.File
import java.io.InputStream
import java.io.OutputStream
import java.security.MessageDigest
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

private const val UPLOAD_LIMIT = 12L * 1024 * 1024
private const val RESULT_LIMIT = 48L * 1024 * 1024

internal suspend fun uploadServerProject(context: Context, api: ProjectPipelineApi, uri: Uri,
                                         title: String, token: String?): PhotoProjectDto = withContext(Dispatchers.IO) {
    val temp = File.createTempFile("pcvision-upload-", ".image", context.cacheDir)
    try {
        context.contentResolver.openInputStream(uri)?.use { input ->
            temp.outputStream().use { copyBounded(input, it, UPLOAD_LIMIT) }
        } ?: error("Не удалось открыть фотографию")
        val image = MultipartBody.Part.createFormData("image", "source.image",
            temp.asRequestBody("application/octet-stream".toMediaType()))
        api.createProject(image, title.toRequestBody("text/plain".toMediaType()), token)
    } finally { temp.delete() }
}

internal fun versionFilename(version: ProjectVersionDto): String {
    val ext = when (version.contentType) { "image/jpeg" -> "jpg"; "image/webp" -> "webp"; else -> "png" }
    return "PCVision_${version.id.take(12)}.$ext"
}

internal suspend fun exportServerVersion(context: Context, api: ProjectPipelineApi, projectId: String,
                                        version: ProjectVersionDto, destination: Uri, token: String?) = withContext(Dispatchers.IO) {
    val temp = File.createTempFile("pcvision-export-", ".image", context.cacheDir)
    try {
        api.image(projectId, version.id, token).use { response ->
            response.byteStream().use { input -> temp.outputStream().use { copyBounded(input, it, RESULT_LIMIT) } }
        }
        val md = MessageDigest.getInstance("SHA-256")
        temp.inputStream().use { input ->
            val buffer = ByteArray(64 * 1024)
            while (true) { val n = input.read(buffer); if (n < 0) break; md.update(buffer, 0, n) }
        }
        val actual = md.digest().joinToString("") { "%02x".format(it.toInt() and 255) }
        require(version.sha256 != null && actual == version.sha256) { "SHA-256 файла не совпадает" }
        context.contentResolver.openOutputStream(destination, "wt")?.use { output ->
            temp.inputStream().use { it.copyTo(output) }
        } ?: error("Не удалось записать файл")
    } finally { temp.delete() }
}

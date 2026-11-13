package com.example.pc_vision.history

import android.content.Context
import android.net.Uri
import android.util.AtomicFile
import android.util.Base64
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.util.UUID

/** S11 local-only persistence. Files survive app restarts; uninstalling/clearing app data removes them. */
class LocalHistoryStore(private val context: Context) {
    private val dir = File(context.filesDir, "pcvision_history").apply { mkdirs() }
    private val index = AtomicFile(File(dir, "index.json"))
    private val safeName = Regex("[a-zA-Z0-9_.-]{1,120}")

    @Synchronized fun versions(): List<HistoryVersion> = readIndex().first
    @Synchronized fun presets(): List<SavedPreset> = readIndex().second

    fun sourceFile(entry: HistoryVersion): File = checkedFile(entry.sourceFile)
    fun resultFile(entry: HistoryVersion): File = checkedFile(entry.resultFile)

    private fun checkedFile(name: String): File {
        require(safeName.matches(name) && name != "." && name != "..") { "Некорректное имя архивного файла" }
        return File(dir, name)
    }

    @Synchronized
    fun append(
        uri: Uri,
        sessionId: String,
        parentId: String?,
        methodId: String,
        title: String,
        params: Map<String, String>,
        dataUri: String
    ): HistoryVersion {
        val (items, savedPresets) = readIndex()
        if (items.size >= 120) throw IOException("История достигла лимита 120 версий. Удалите ненужные записи.")
        require(Regex("[a-zA-Z0-9-]{1,80}").matches(sessionId)) { "Некорректный идентификатор сессии" }
        if (parentId != null && items.none { it.id == parentId && it.sessionId == sessionId }) {
            throw IOException("Предыдущая версия не найдена")
        }
        val sourceName = "source_$sessionId.bin"
        val source = checkedFile(sourceName)
        val createdSource = !source.isFile
        val id = UUID.randomUUID().toString()
        val png = dataUri.startsWith("data:image/png;", ignoreCase = true)
        val ext = if (png) ".png" else ".jpg"
        val resultName = "result_$id$ext"
        val result = checkedFile(resultName)
        try {
            if (createdSource) {
                // Copy original once: a gallery URI may disappear, and cache files may be purged.
                val input = context.contentResolver.openInputStream(uri)
                    ?: throw IOException("Недоступен оригинал фотографии")
                input.use { stream ->
                    FileOutputStream(source).use { output -> copyLimited(stream, output, 12L * 1024 * 1024) }
                }
            }
            val encoded = dataUri.substringAfter(',', dataUri)
            if (encoded.length > 30_000_000) throw IOException("Результат слишком велик для истории")
            val bytes = Base64.decode(encoded, Base64.DEFAULT)
            if (bytes.isEmpty() || bytes.size > 20L * 1024 * 1024) {
                throw IOException("Недопустимый размер файла результата")
            }
            FileOutputStream(result).use { it.write(bytes); it.fd.sync() }
            val item = HistoryVersion(id, sessionId, parentId, System.currentTimeMillis(),
                methodId, title.take(120), params, sourceName, resultName, png)
            writeIndex(items + item, savedPresets)
            return item
        } catch (error: Exception) {
            result.delete()
            if (createdSource) source.delete()
            throw error
        }
    }

    @Synchronized
    fun toggleFavorite(id: String): List<HistoryVersion> {
        val (items, savedPresets) = readIndex()
        val updated = items.map { if (it.id == id) it.copy(favorite = !it.favorite) else it }
        writeIndex(updated, savedPresets)
        return updated
    }

    @Synchronized
    fun deleteVersion(id: String): List<HistoryVersion> {
        val (items, savedPresets) = readIndex()
        val item = items.firstOrNull { it.id == id } ?: return items
        val updated = items.filterNot { it.id == id }
        // Commit metadata first. If it fails, no stored file is removed.
        writeIndex(updated, savedPresets)
        resultFile(item).delete()
        if (updated.none { it.sessionId == item.sessionId }) sourceFile(item).delete()
        return updated
    }

    @Synchronized
    fun savePreset(name: String, methodId: String, parameters: Map<String, String>): List<SavedPreset> {
        val (items, presets) = readIndex()
        if (presets.size >= 60) throw IOException("Пресетов слишком много (лимит 60)")
        require(name.isNotBlank() && name.length <= 60) { "Имя пресета: 1–60 символов" }
        val saved = presets + SavedPreset(UUID.randomUUID().toString(), name.trim(), methodId,
            parameters, System.currentTimeMillis())
        writeIndex(items, saved)
        return saved
    }

    @Synchronized
    fun deletePreset(id: String): List<SavedPreset> {
        val (items, presets) = readIndex()
        val next = presets.filterNot { it.id == id }
        writeIndex(items, next)
        return next
    }

    private fun readIndex(): Pair<List<HistoryVersion>, List<SavedPreset>> {
        if (!index.baseFile.exists() && !File(dir, "index.json.bak").exists()
            && !File(dir, "index.json.new").exists()) {
            return emptyList<HistoryVersion>() to emptyList()
        }
        // Never overwrite a damaged history index as if it were empty.
        val json = try { JSONObject(index.openRead().bufferedReader().use { it.readText() }) }
                   catch (error: Exception) { throw IOException("Не удалось прочитать историю. Файлы сохранены.", error) }
        val versions = mutableListOf<HistoryVersion>()
        val records = json.optJSONArray("versions") ?: JSONArray()
        for (i in 0 until records.length()) runCatching {
            val obj = records.getJSONObject(i)
            val result = obj.getString("resultFile")
            val source = obj.getString("sourceFile")
            if (!checkedFile(result).isFile || !checkedFile(source).isFile) return@runCatching
            versions += HistoryVersion(
                obj.getString("id"), obj.getString("sessionId"),
                obj.optString("parentId").takeIf { it.isNotBlank() }, obj.getLong("createdAt"),
                obj.getString("methodId"), obj.optString("title"),
                parseParams(obj.optJSONObject("params")), source, result,
                obj.optBoolean("png"), obj.optBoolean("favorite")
            )
        }
        val presets = mutableListOf<SavedPreset>()
        val saved = json.optJSONArray("presets") ?: JSONArray()
        for (i in 0 until saved.length()) runCatching {
            val item = saved.getJSONObject(i)
            presets += SavedPreset(item.getString("id"), item.getString("name"),
                item.getString("methodId"), parseParams(item.optJSONObject("params")),
                item.optLong("createdAt"))
        }
        return versions to presets
    }

    private fun writeIndex(versions: List<HistoryVersion>, presets: List<SavedPreset>) {
        val obj = JSONObject()
        obj.put("schema", 1)
        val records = JSONArray()
        versions.forEach { item ->
            records.put(JSONObject()
                .put("id", item.id).put("sessionId", item.sessionId)
                .put("parentId", item.parentId ?: "").put("createdAt", item.createdAt)
                .put("methodId", item.methodId).put("title", item.title)
                .put("params", JSONObject(item.parameters))
                .put("sourceFile", item.sourceFile).put("resultFile", item.resultFile)
                .put("png", item.isPng).put("favorite", item.favorite))
        }
        obj.put("versions", records)
        obj.put("presets", JSONArray().apply { presets.forEach { item ->
            put(JSONObject().put("id", item.id).put("name", item.name)
                .put("methodId", item.methodId).put("params", JSONObject(item.parameters))
                .put("createdAt", item.createdAt))
        } })
        val stream = index.startWrite()
        try {
            stream.write(obj.toString().toByteArray(Charsets.UTF_8))
            index.finishWrite(stream)
        } catch (error: Exception) {
            index.failWrite(stream)
            throw error
        }
    }

    private fun parseParams(json: JSONObject?): Map<String, String> {
        if (json == null) return emptyMap()
        val keys = json.keys()
        val values = mutableMapOf<String, String>()
        while (keys.hasNext()) {
            val key = keys.next()
            values[key] = json.optString(key)
        }
        return values
    }

    private fun copyLimited(input: java.io.InputStream, output: FileOutputStream, limit: Long) {
        val buffer = ByteArray(64 * 1024)
        var count = 0L
        while (true) {
            val read = input.read(buffer)
            if (read == -1) return
            count += read
            if (count > limit) throw IOException("Оригинал превышает лимит 12 МиБ")
            output.write(buffer, 0, read)
        }
    }
}

package com.example.pc_vision.batch

import android.content.Context
import android.graphics.BitmapFactory
import android.net.Uri
import android.provider.OpenableColumns
import com.example.pc_vision.history.HistoryVersion
import com.example.pc_vision.history.LocalHistoryStore
import com.example.pc_vision.network.RetrofitInstance
import com.example.pc_vision.network.dto.MethodDto
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject
import retrofit2.HttpException
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.util.UUID
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/** S11: client-side sequential queue. No long-running operation on the Compose UI thread.
 * Only successful results are persisted to history; failed/cancelled sources are retained for retry.
 * This queue is ViewModel-scoped, NOT a durable server worker. Finished results survive in history.
 */
class BatchCoordinator(
    private val context: Context,
    private val archive: LocalHistoryStore,
    private val scope: CoroutineScope,
    private val onSaved: (HistoryVersion) -> Unit
) {
    private val _items = MutableStateFlow<List<BatchItem>>(emptyList())
    val items: StateFlow<List<BatchItem>> = _items
    private val _running = MutableStateFlow(false)
    val running: StateFlow<Boolean> = _running
    private val _importing = MutableStateFlow(false)
    val importing: StateFlow<Boolean> = _importing
    private val _exporting = MutableStateFlow(false)
    val exporting: StateFlow<Boolean> = _exporting
    private val _message = MutableStateFlow<String?>(null)
    val message: StateFlow<String?> = _message
    private var worker: Job? = null
    private var selectedMethod = ""
    private var selectedParameters = emptyMap<String, String>()
    private val allowedExtensions = setOf("jpg", "jpeg", "png", "webp")

    fun enqueueGallery(uris: List<Uri>) {
        if (_running.value || _importing.value) return
        if (!BatchPlan.canEnqueue(_items.value.size, uris.size)) {
            _message.value = "Можно выбрать не более 12 фотографий. Удалите лишние и повторите."
            return
        }
        _importing.value = true
        scope.launch {
            var added = 0
            try {
                for (uri in uris) {
                    val name = galleryName(uri)
                    val file = withContext(Dispatchers.IO) { importPhoto(uri, "jpg") }
                    _items.value = _items.value + BatchItem(UUID.randomUUID().toString(), name, Uri.fromFile(file))
                    added++
                }
                _message.value = "Добавлено фотографий: $added"
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _message.value = "Добавлено: $added. Остальные не импортированы: ${error.message}"
            } finally {
                _importing.value = false
            }
        }
    }

    fun enqueueAsset(fileName: String) {
        if (_running.value || _importing.value) return
        if (!BatchPlan.canEnqueue(_items.value.size, 1)) {
            _message.value = "Предел — 12 изображений"
            return
        }
        if (fileName.substringAfterLast('.', "").lowercase() !in allowedExtensions ||
            '/' in fileName || '\\' in fileName) {
            _message.value = "Некорректное имя встроенного изображения"
            return
        }
        _importing.value = true
        scope.launch {
            try {
                val file = withContext(Dispatchers.IO) {
                    require(context.assets.list("sprite")?.contains(fileName) == true) {
                        "Такого файла нет в assets/sprite"
                    }
                    context.assets.open("sprite/$fileName").use { input ->
                        val target = File.createTempFile("pcvision_batch_", ".${fileName.substringAfterLast('.')}", context.cacheDir)
                        try {
                            FileOutputStream(target).use { copyLimited(input, it) }
                            validateImage(target)
                            target
                        } catch (error: Exception) {
                            target.delete()
                            throw error
                        }
                    }
                }
                _items.value = _items.value + BatchItem(
                    UUID.randomUUID().toString(), "Спрайт $fileName", Uri.fromFile(file))
                _message.value = "Спрайт добавлен"
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _message.value = "Ошибка добавления: ${error.message}"
            } finally { _importing.value = false }
        }
    }

    fun remove(id: String) {
        if (_running.value || _importing.value || _exporting.value) return
        val entry = _items.value.firstOrNull { it.id == id } ?: return
        _items.value = _items.value.filterNot { it.id == id }
        deleteImportedSource(entry)
    }

    fun clear() {
        if (_running.value || _importing.value || _exporting.value) return
        _items.value.forEach(::deleteImportedSource)
        _items.value = emptyList()
        _message.value = null
    }

    fun cancel() {
        if (_running.value) {
            _message.value = "Остановка очереди запрошена; сохранённые результаты не удаляются"
            worker?.cancel()
        }
    }

    fun run(method: MethodDto?, chosenPreset: Map<String, String> = emptyMap(), retryOnly: Boolean = false) {
        if (_running.value || _importing.value || _exporting.value) return
        if (method == null || "REFERENCE_IMAGE" in method.inputTypes) {
            _message.value = "Выберите обычный метод для одной фотографии"
            return
        }
        if (!retryOnly && _items.value.none { it.status == BatchStatus.QUEUED }) {
            _message.value = "Сначала добавьте фотографии"
            return
        }
        val validKeys = method.parameters.map { it.key }.toSet()
        val numericKeys = method.parameters.filter { it.type == "float" || it.type == "integer" }
            .map { it.key }.toSet()
        val defaults = method.parameters.associate { it.key to it.defaultText }
        val params = (defaults + chosenPreset.filterKeys { it in validKeys }).mapValues { (key, value) ->
            if (key in numericKeys) value.replace(',', '.') else value
        }
        if (retryOnly) {
            _items.value = _items.value.map {
                if (BatchPlan.pendingForRetry(it.status)) it.copy(status = BatchStatus.QUEUED, error = null)
                else it
            }
            if (_items.value.none { it.status == BatchStatus.QUEUED }) return
        }
        selectedMethod = method.methodId
        selectedParameters = params
        _running.value = true
        _message.value = "Пакетная обработка запущена"
        worker = scope.launch {
            try {
                for (item in _items.value.filter { it.status == BatchStatus.QUEUED }) {
                    kotlinx.coroutines.currentCoroutineContext().ensureActive()
                    update(item.id) { it.copy(status = BatchStatus.RUNNING, error = null) }
                    try {
                        val entry = withContext(Dispatchers.IO) { processOne(item, method, params) }
                        update(item.id) { it.copy(status = BatchStatus.SAVED, versionId = entry.id) }
                        onSaved(entry)
                    } catch (cancelled: CancellationException) {
                        update(item.id) { it.copy(status = BatchStatus.CANCELLED, error = "Отменено") }
                        throw cancelled
                    } catch (error: Exception) {
                        val reason = if (error is HttpException) {
                            val raw = runCatching { error.response()?.errorBody()?.string() }.getOrNull().orEmpty()
                            runCatching { JSONObject(raw).optString("user_message") }.getOrNull()
                                ?.takeIf { it.isNotBlank() } ?: "HTTP ${error.code()}"
                        } else error.message ?: "Ошибка обработки"
                        update(item.id) { it.copy(status = BatchStatus.FAILED, error = reason.take(180)) }
                    }
                }
                _message.value = "Очередь завершена: ${_items.value.count { it.status == BatchStatus.SAVED }} сохранено, " +
                    "${_items.value.count { it.status == BatchStatus.FAILED }} ошибок"
            } catch (_: CancellationException) {
                _items.value = _items.value.map {
                    if (it.status == BatchStatus.QUEUED || it.status == BatchStatus.RUNNING)
                        it.copy(status = BatchStatus.CANCELLED, error = "Отменено") else it
                }
                _message.value = "Очередь остановлена. Успешные результаты в истории."
            } finally { _running.value = false }
        }
    }

    fun retry(method: MethodDto?) {
        if (method?.methodId != selectedMethod || selectedMethod.isBlank()) {
            _message.value = "Выберите метод предыдущего запуска для повтора"
            return
        }
        run(method, selectedParameters, retryOnly = true)
    }

    /** SAF destination from ACTION_CREATE_DOCUMENT; do not use file:// or storage permission. */
    fun exportZip(destination: Uri) {
        if (_running.value || _exporting.value || _importing.value) return
        val saved = _items.value.filter { it.status == BatchStatus.SAVED && it.versionId != null }
        if (saved.isEmpty()) { _message.value = "Нет результатов для ZIP"; return }
        _exporting.value = true
        scope.launch {
            try {
                val count = withContext(Dispatchers.IO) {
                    val versions = archive.versions().associateBy { it.id }
                    val output = context.contentResolver.openOutputStream(destination, "w")
                        ?: throw IOException("Не удалось открыть файл ZIP")
                    var written = 0
                    output.use { raw ->
                        ZipOutputStream(raw.buffered()).use { zip ->
                            val manifest = JSONArray()
                            saved.forEachIndexed { index, item ->
                                val record = versions[item.versionId] ?: return@forEachIndexed
                                val file = archive.resultFile(record)
                                if (!file.isFile) return@forEachIndexed
                                val name = BatchPlan.zipName(index + 1, record.id, record.isPng)
                                zip.putNextEntry(ZipEntry(name))
                                file.inputStream().use { input -> input.copyTo(zip, 64 * 1024) }
                                zip.closeEntry()
                                manifest.put(JSONObject().put("file", name).put("method", record.methodId)
                                    .put("image", item.title).put("parameters", JSONObject(record.parameters)))
                                written++
                            }
                            zip.putNextEntry(ZipEntry("manifest.json"))
                            zip.write(JSONObject().put("schema", 1).put("results", manifest)
                                .toString(2).toByteArray(Charsets.UTF_8))
                            zip.closeEntry()
                        }
                    }
                    if (written == 0) throw IOException("Нет сохранённых файлов для экспорта")
                    written
                }
                _message.value = "ZIP создан: $count результатов"
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _message.value = "ZIP не сохранён: ${error.message}. Удалите неполный файл, если он появился."
            } finally { _exporting.value = false }
        }
    }

    private fun update(id: String, transform: (BatchItem) -> BatchItem) {
        _items.value = _items.value.map { if (it.id == id) transform(it) else it }
    }

    private fun galleryName(uri: Uri): String {
        return runCatching {
            context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)
                ?.use { cursor -> if (cursor.moveToFirst()) cursor.getString(0) else null }
        }.getOrNull()?.take(80) ?: "Фотография ${_items.value.size + 1}"
    }

    private fun importPhoto(uri: Uri, ext: String): File {
        val target = File.createTempFile("pcvision_batch_", ".$ext", context.cacheDir)
        try {
            context.contentResolver.openInputStream(uri)?.use { input ->
                FileOutputStream(target).use { copyLimited(input, it) }
            } ?: throw IOException("Фото недоступно")
            validateImage(target)
            return target
        } catch (error: Exception) {
            target.delete()
            throw error
        }
    }

    private fun validateImage(file: File) {
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeFile(file.absolutePath, bounds)
        if (bounds.outWidth < 1 || bounds.outHeight < 1) throw IOException("Неизвестный формат фотографии")
        if (bounds.outWidth.toLong() * bounds.outHeight.toLong() > 12_000_000L)
            throw IOException("Разрешение выше 12 млн пикселей")
    }

    private fun copyLimited(input: java.io.InputStream, output: FileOutputStream) {
        val buffer = ByteArray(64 * 1024)
        var sum = 0L
        while (true) {
            val count = input.read(buffer)
            if (count < 0) break
            sum += count
            if (sum > 12L * 1024 * 1024) throw IOException("Фото больше 12 МиБ")
            output.write(buffer, 0, count)
        }
    }

    private suspend fun processOne(item: BatchItem, method: MethodDto,
        params: Map<String, String>): HistoryVersion {
        val path = item.source.path ?: throw IOException("Фото недоступно")
        val file = File(path)
        if (file.parentFile?.canonicalFile != context.cacheDir.canonicalFile ||
            !file.name.startsWith("pcvision_batch_") || !file.isFile)
            throw IOException("Исходный файл очереди не найден")
        val multipart = MultipartBody.Part.createFormData(
            "image", file.name, file.asRequestBody("image/*".toMediaTypeOrNull()))
        val fields = (params + ("method" to method.methodId)).mapValues { (_, value) ->
            value.toRequestBody("text/plain".toMediaTypeOrNull())
        }
        val response = RetrofitInstance.api.processImageDynamic(multipart, null, fields)
        return archive.append(item.source, UUID.randomUUID().toString(), null,
            method.methodId, method.nameRu, params, response.processed)
    }

    private fun deleteImportedSource(item: BatchItem) {
        val file = item.source.path?.let(::File) ?: return
        if (file.parentFile?.canonicalFile == context.cacheDir.canonicalFile &&
            file.name.startsWith("pcvision_batch_")) file.delete()
    }
}

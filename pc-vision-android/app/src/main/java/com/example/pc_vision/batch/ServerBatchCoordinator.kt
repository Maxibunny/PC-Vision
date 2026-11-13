package com.example.pc_vision.batch

import android.content.Context
import android.net.Uri
import com.example.pc_vision.network.RetrofitInstance
import com.example.pc_vision.network.ServerBatchDto
import com.example.pc_vision.network.dto.MethodDto
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import retrofit2.HttpException
import java.io.File
import java.io.IOException

/** Separate durable server queue. Keeps only the last job UUID locally.
 * Django stores sources/results and the worker owns execution: closing Android doesn't cancel the job.
 */
class ServerBatchCoordinator(private val context: Context, private val scope: CoroutineScope) {
    private val prefs = context.getSharedPreferences("pcvision_server_batch", Context.MODE_PRIVATE)
    private val _state = MutableStateFlow<ServerBatchDto?>(null)
    val state: StateFlow<ServerBatchDto?> = _state
    private val _busy = MutableStateFlow(false)
    val busy: StateFlow<Boolean> = _busy
    private val _message = MutableStateFlow<String?>(null)
    val message: StateFlow<String?> = _message
    private var watcher: Job? = null
    private var lastId: String? = prefs.getString("last_id", null)

    init { lastId?.let(::watch) }

    fun submit(items: List<BatchItem>, method: MethodDto?, preset: Map<String, String>) {
        if (_busy.value || method == null || items.isEmpty()) return
        if ("REFERENCE_IMAGE" in method.inputTypes) {
            _message.value = "Нужен метод для одной фотографии"; return
        }
        if (!BatchPlan.canEnqueue(0, items.size)) {
            _message.value = "Не более 12 фотографий"; return
        }
        _busy.value = true
        scope.launch {
            try {
                val fields = method.parameters.associate { it.key to it.defaultText } +
                    preset.filterKeys { key -> method.parameters.any { it.key == key } }
                val photos = withContext(Dispatchers.IO) {
                    items.map { item ->
                        val path = item.source.path ?: throw IOException("Фото недоступно")
                        val file = File(path)
                        require(file.isFile && file.canonicalFile.parentFile == context.cacheDir.canonicalFile &&
                            file.name.startsWith("pcvision_batch_")) { "Фото очереди не найдено" }
                        MultipartBody.Part.createFormData("images", item.title.take(65) + ".jpg",
                            file.asRequestBody("image/*".toMediaTypeOrNull()))
                    }
                }
                val response = RetrofitInstance.api.createServerBatch(
                    photos, method.methodId.toRequestBody("text/plain".toMediaTypeOrNull()),
                    JSONObject(fields).toString().toRequestBody("application/json".toMediaTypeOrNull())
                )
                // Persist job token only after the server confirms creation.
                prefs.edit().putString("last_id", response.id).apply()
                lastId = response.id
                _state.value = response
                _message.value = "Пакет передан на сервер. Worker обработает его независимо от Android."
                watch(response.id)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _message.value = "Передача пакета: ${explain(error)}"
            } finally {
                _busy.value = false
            }
        }
    }

    fun refresh() { lastId?.let(::watch) ?: run { _message.value = "Серверных заданий ещё нет" } }

    private fun watch(id: String) {
        watcher?.cancel()
        watcher = scope.launch {
            try {
                while (isActive) {
                    val response = RetrofitInstance.api.serverBatch(id)
                    if (id != lastId) break
                    _state.value = response
                    if (response.status !in setOf("queued", "running")) break
                    delay(3000)
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _message.value = "Проверка очереди: ${explain(error)}. Нажмите «Обновить»."
            }
        }
    }

    fun cancel() = control { id -> RetrofitInstance.api.cancelServerBatch(id) }
    fun retry() = control { id -> RetrofitInstance.api.retryServerBatch(id) }

    private fun control(request: suspend (String) -> ServerBatchDto) {
        val id = lastId ?: return
        if (_busy.value) return
        _busy.value = true
        scope.launch {
            try {
                val response = request(id)
                _state.value = response
                _message.value = if (response.cancelRequested) "Отмена отправлена серверу" else "Повтор поставлен в очередь"
                watch(id)
            } catch (cancelled: CancellationException) { throw cancelled }
            catch (error: Exception) { _message.value = explain(error) }
            finally { _busy.value = false }
        }
    }

    fun exportZip(destination: Uri) {
        val job = _state.value ?: return
        if (_busy.value || job.saved == 0) return
        _busy.value = true
        scope.launch {
            try {
                val written = withContext(Dispatchers.IO) {
                    RetrofitInstance.api.downloadServerBatch(job.id).use { body ->
                        val output = context.contentResolver.openOutputStream(destination, "w")
                            ?: throw IOException("Невозможно открыть ZIP для записи")
                        output.use { out ->
                            var total = 0L
                            body.byteStream().use { input ->
                                val bytes = ByteArray(65536)
                                while (true) {
                                    val count = input.read(bytes)
                                    if (count < 0) break
                                    total += count
                                    if (total > 300L * 1024 * 1024) throw IOException("Слишком большой архив")
                                    out.write(bytes, 0, count)
                                }
                            }
                            total
                        }
                    }
                }
                _message.value = "Серверный ZIP сохранён ($written байт)"
            } catch (cancelled: CancellationException) { throw cancelled }
            catch (error: Exception) { _message.value = "ZIP не сохранён: ${explain(error)}" }
            finally { _busy.value = false }
        }
    }

    private fun explain(error: Exception): String {
        if (error is HttpException) {
            val raw = runCatching { error.response()?.errorBody()?.string() }.getOrNull().orEmpty()
            return runCatching { JSONObject(raw).optString("user_message") }.getOrNull()
                ?.takeIf { it.isNotBlank() } ?: "HTTP ${error.code()}"
        }
        return error.message?.take(150) ?: "Нет подключения к Django"
    }
}

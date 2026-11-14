package com.example.pc_vision.ai

import android.content.Context
import android.net.Uri
import com.example.pc_vision.network.NeuralStatusDto
import com.example.pc_vision.network.NeuralProcessDto
import com.example.pc_vision.network.RetrofitInstance
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import retrofit2.HttpException
import java.io.ByteArrayOutputStream
import java.io.IOException

/** S17 neural models are optional and never silently replaced with a classical filter. */
class NeuralCoordinator(
    private val context: Context,
    private val scope: CoroutineScope,
    private val onResult: suspend (NeuralProcessDto, Uri, Map<String, String>) -> Unit
) {
    private val _status = MutableStateFlow<NeuralStatusDto?>(null)
    val status: StateFlow<NeuralStatusDto?> = _status
    private val _busy = MutableStateFlow(false)
    val busy: StateFlow<Boolean> = _busy
    private val _notice = MutableStateFlow("S17: проверьте наличие установленных ONNX-моделей")
    val notice: StateFlow<String> = _notice
    private var job: Job? = null
    private var generation = 0L

    fun refresh() {
        scope.launch {
            try {
                _status.value = RetrofitInstance.aiApi.neuralStatus()
                val ready = _status.value?.readyCount ?: 0
                _notice.value = "Установлено AI-методов: $ready из 4. Для установки: 11_SETUP_NEURAL_MODELS.cmd"
            } catch (exc: CancellationException) { throw exc }
            catch (exc: Exception) { _notice.value = "Не удалось проверить AI-модели: ${explain(exc)}" }
        }
    }

    fun resetForImageChange() {
        generation++
        job?.cancel()
        _busy.value = false
        _notice.value = "Фотография изменена. Предыдущее AI-задание отменено в приложении."
    }

    fun cancel() {
        generation++
        job?.cancel()
        _busy.value = false
        _notice.value = "Запрос отменён в Android; запущенный серверный инференс может завершаться."
    }

    fun run(methodId: String, parameters: Map<String, String>, uri: Uri?) {
        if (_busy.value) return
        val op = _status.value?.operations?.firstOrNull { it.methodId == methodId }
        if (op?.ready != true) {
            _notice.value = "Эта модель ещё не готова. Запустите 11_SETUP_NEURAL_MODELS.cmd и обновите статус."
            return
        }
        if (uri == null) { _notice.value = "Выберите фотографию A на главном экране"; return }
        val ticket = ++generation
        _busy.value = true
        _notice.value = "Выполняется ${op.nameRu} на компьютере..."
        job = scope.launch {
            try {
                val bytes = withContext(Dispatchers.IO) { readLimited(uri) }
                val part = MultipartBody.Part.createFormData(
                    "image", "pcvision_s17.png", bytes.toRequestBody("image/*".toMediaTypeOrNull()))
                val json = JSONObject()
                parameters.forEach { (key, raw) ->
                    require(op.parameters.any { it.key == key }) { "Неизвестный параметр: $key" }
                    val number = raw.toDoubleOrNull() ?: throw IllegalArgumentException("Неверный параметр: $key")
                    require(number.isFinite()) { "Нечисловой параметр: $key" }
                    json.put(key, number)
                }
                val result = RetrofitInstance.workflowApi.neuralProcess(
                    part, methodId.toRequestBody("text/plain".toMediaTypeOrNull()),
                    json.toString().toRequestBody("application/json".toMediaTypeOrNull()))
                if (ticket == generation) {
                    onResult(result, uri, parameters)
                    if (ticket == generation) _notice.value = "Готово: ${op.nameRu}. Результат открыт и сохранён в истории."
                }
            } catch (exc: CancellationException) { throw exc }
            catch (exc: Exception) { if (ticket == generation) _notice.value = "Ошибка S17: ${explain(exc)}" }
            finally { if (ticket == generation) _busy.value = false }
        }
    }

    private fun readLimited(uri: Uri): ByteArray =
        context.contentResolver.openInputStream(uri)?.use { stream ->
            val output = ByteArrayOutputStream()
            val buffer = ByteArray(64 * 1024)
            var count = 0
            while (true) {
                val read = stream.read(buffer)
                if (read < 0) break
                count += read
                if (count > 12 * 1024 * 1024) throw IOException("Фото больше 12 МиБ")
                output.write(buffer, 0, read)
            }
            output.toByteArray()
        } ?: throw IOException("Фотография недоступна")

    private fun explain(error: Exception): String {
        if (error is HttpException) {
            val data = runCatching { error.response()?.errorBody()?.string() }.getOrNull()
            return runCatching { JSONObject(data ?: "{}").optString("user_message") }.getOrNull()
                ?.takeIf { it.isNotBlank() } ?: "HTTP ${error.code()}"
        }
        return error.message?.take(160) ?: "Проверьте Django и ONNX Runtime"
    }
}

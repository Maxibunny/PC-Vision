package com.example.pc_vision.ai

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.util.Base64
import com.example.pc_vision.network.AiWorkflowLogEntry
import com.example.pc_vision.network.AiWorkflowPlanDto
import com.example.pc_vision.network.AiWorkflowStepDto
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

/** S16: explicit confirmation per step; accepted outputs are archived before next step. */
class AiWorkflowCoordinator(
    private val context: Context,
    private val scope: CoroutineScope,
    private val onAccepted: suspend (AiWorkflowStepDto, Uri) -> Unit
) {
    private val _plan = MutableStateFlow<AiWorkflowPlanDto?>(null)
    val plan: StateFlow<AiWorkflowPlanDto?> = _plan
    private val _busy = MutableStateFlow(false)
    val busy: StateFlow<Boolean> = _busy
    private val _notice = MutableStateFlow("Составьте план из 2–3 методов. До подтверждения обработка не выполняется.")
    val notice: StateFlow<String> = _notice
    private val _logs = MutableStateFlow<List<AiWorkflowLogEntry>>(emptyList())
    val logs: StateFlow<List<AiWorkflowLogEntry>> = _logs
    private val _previous = MutableStateFlow<Bitmap?>(null)
    val previous: StateFlow<Bitmap?> = _previous
    private val _preview = MutableStateFlow<Bitmap?>(null)
    val preview: StateFlow<Bitmap?> = _preview
    private var originUri: Uri? = null
    private var inputBytes: ByteArray? = null
    private var continuation: String? = null
    private var operation: Job? = null
    private var generation = 0L

    fun resetForImageChange() {
        generation++
        operation?.cancel()
        _plan.value = null
        _logs.value = emptyList()
        _busy.value = false
        _previous.value = null
        _preview.value = null
        originUri = null
        inputBytes = null
        continuation = null
        _notice.value = "Фотография изменена — создайте новый план."
    }

    fun cancel() {
        generation++
        operation?.cancel()
        _busy.value = false
        _plan.value = null
        continuation = null
        inputBytes = null
        _notice.value = "Продолжение остановлено. Уже сохранённые результаты остались в истории."
    }

    fun propose(prompt: String, image: Uri?) {
        if (_busy.value) return
        if (image == null || prompt.isBlank() || prompt.length > 600) {
            _notice.value = "Выберите фото A и укажите задачу длиной 1–600 символов"
            return
        }
        val ticket = ++generation
        _plan.value = null
        _logs.value = emptyList()
        _preview.value = null
        _previous.value = null
        continuation = null
        inputBytes = null
        originUri = image
        _busy.value = true
        _notice.value = "Модель формирует план по реальному каталогу MCP..."
        operation = scope.launch {
            try {
                val original = withContext(Dispatchers.IO) { readPhoto(image) }
                val response = RetrofitInstance.workflowApi.workflowPlan(part(original),
                    prompt.trim().toRequestBody("text/plain".toMediaTypeOrNull()))
                if (ticket == generation) {
                    if (response.steps.size !in 2..3) throw IOException("Сервер вернул некорректный план")
                    _plan.value = response
                    continuation = response.token
                    inputBytes = original
                    _notice.value = "План готов. Изображение не изменено — проверьте и подтвердите первый шаг."
                }
            } catch (error: CancellationException) { throw error }
            catch (error: Exception) { if (ticket == generation) _notice.value = describe(error) }
            finally { if (ticket == generation) _busy.value = false }
        }
    }

    fun nextStep() {
        val approved = _plan.value ?: run {
            _notice.value = "Сначала составьте план"; return
        }
        val token = continuation ?: run { _notice.value = "Цепочка завершена"; return }
        val data = inputBytes ?: run { _notice.value = "Текущая фотография недоступна"; return }
        val origin = originUri ?: return
        if (_busy.value) return
        val index = _logs.value.size
        if (index !in approved.steps.indices) return
        val ticket = ++generation
        _busy.value = true
        _notice.value = "MCP выполняет шаг ${index + 1} из ${approved.steps.size}; затем AI оценит результат..."
        operation = scope.launch {
            try {
                val response = RetrofitInstance.workflowApi.workflowStep(part(data),
                    token.toRequestBody("text/plain".toMediaTypeOrNull()))
                if (ticket == generation) {
                    if (response.stepIndex != index || response.toolName != approved.steps[index].toolName) {
                        throw IOException("Сервер вернул несогласованный шаг")
                    }
                    val decoded = withContext(Dispatchers.Default) { decodeResult(response.resultImage) }
                    if (response.accepted) {
                        onAccepted(response, origin) // archive the accepted step before advancing
                        if (ticket == generation) {
                            _previous.value = withContext(Dispatchers.Default) { thumbnail(data) }
                            _preview.value = thumbnail(decoded)
                            inputBytes = decoded
                        }
                    }
                    if (ticket == generation) {
                        _logs.value = _logs.value + AiWorkflowLogEntry(
                            index + 1, response.nameRu, response.toolName, response.category,
                            response.assessment.verdict, response.assessment.reason, response.accepted,
                            response.metrics.mse, response.metrics.psnrDb)
                        continuation = if (response.accepted) response.nextToken?.takeIf { it.isNotBlank() } else null
                        _notice.value = when {
                            !response.accepted -> "AI предполагает ухудшение. Цепочка остановлена; предыдущие версии сохранены."
                            continuation == null -> "Все ${approved.steps.size} шага выполнены. Результаты сохранены в истории."
                            else -> "Шаг ${index + 1} сохранён. Проверьте результат перед следующим шагом."
                        }
                    }
                }
            } catch (error: CancellationException) { throw error }
            catch (error: Exception) { if (ticket == generation) _notice.value = describe(error) }
            finally { if (ticket == generation) _busy.value = false }
        }
    }

    private fun part(bytes: ByteArray): MultipartBody.Part = MultipartBody.Part.createFormData(
        "image", "current_image.png", bytes.toRequestBody("image/*".toMediaTypeOrNull()))

    private fun readPhoto(uri: Uri): ByteArray =
        context.contentResolver.openInputStream(uri)?.use { stream ->
            val out = ByteArrayOutputStream()
            val buffer = ByteArray(65536)
            var total = 0
            while (true) {
                val amount = stream.read(buffer)
                if (amount < 0) break
                total += amount
                if (total > 12 * 1024 * 1024) throw IOException("Фотография превышает 12 МиБ")
                out.write(buffer, 0, amount)
            }
            out.toByteArray()
        } ?: throw IOException("Не удалось прочитать фотографию A")

    private fun decodeResult(dataUrl: String): ByteArray {
        if (!dataUrl.startsWith("data:image/") || !dataUrl.contains(";base64,"))
            throw IOException("Сервер вернул некорректное изображение")
        val payload = dataUrl.substringAfter(";base64,")
        if (payload.length > 8_000_000) throw IOException("Результат слишком большой")
        val bytes = try { Base64.decode(payload, Base64.DEFAULT) }
                    catch (error: IllegalArgumentException) { throw IOException("Повреждённый файл результата", error) }
        if (bytes.isEmpty() || bytes.size > 6_000_000 || BitmapFactory.decodeByteArray(bytes, 0, bytes.size) == null)
            throw IOException("Результат не является допустимым изображением")
        return bytes
    }

    private fun thumbnail(bytes: ByteArray): Bitmap? {
        val options = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options)
        val maxDim = maxOf(options.outWidth, options.outHeight)
        val sample = maxOf(1, (maxDim + 399) / 400)
        return BitmapFactory.decodeByteArray(bytes, 0, bytes.size,
            BitmapFactory.Options().apply { inSampleSize = sample })
    }

    private fun describe(error: Exception): String {
        if (error is HttpException) {
            val raw = runCatching { error.response()?.errorBody()?.string() }.getOrNull()
            val message = runCatching { JSONObject(raw ?: "{}").optString("user_message") }.getOrNull()
            return message?.takeIf { it.isNotBlank() } ?: "Ошибка AI-цепочки HTTP ${error.code()}"
        }
        return error.message?.take(180) ?: "Проверьте соединение с Django, Ollama и MCP"
    }
}

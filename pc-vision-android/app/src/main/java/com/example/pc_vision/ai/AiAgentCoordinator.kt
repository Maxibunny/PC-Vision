package com.example.pc_vision.ai

import android.content.Context
import android.net.Uri
import com.example.pc_vision.network.AiAgentPlanDto
import com.example.pc_vision.network.AiAgentResultDto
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

/** S15: a user must confirm the signed plan before any MCP CV tool executes. */
class AiAgentCoordinator(
    private val context: Context,
    private val scope: CoroutineScope,
    private val onResult: suspend (AiAgentResultDto, Uri, AiAgentPlanDto) -> Unit
) {
    private val _plan = MutableStateFlow<AiAgentPlanDto?>(null)
    val plan: StateFlow<AiAgentPlanDto?> = _plan
    private val _busy = MutableStateFlow(false)
    val busy: StateFlow<Boolean> = _busy
    private val _message = MutableStateFlow("Опишите задачу — модель предложит один CV-метод")
    val message: StateFlow<String> = _message
    private var running: Job? = null
    private var generation = 0L
    private var photoA: Uri? = null
    private var photoB: Uri? = null

    fun resetForImageChange() {
        generation++
        running?.cancel()
        _busy.value = false
        _plan.value = null
        photoA = null
        photoB = null
        _message.value = "Фото изменено. Предыдущий план отменён."
    }

    fun cancel() {
        generation++
        running?.cancel()
        _busy.value = false
        _message.value = "Запрос отменён в Android. MCP может завершать уже начатую операцию."
        // Invalidate signed proposal on cancellation; confirmation must be explicit again.
        _plan.value = null
    }

    fun propose(prompt: String, a: Uri?, b: Uri?) {
        if (_busy.value) return
        if (a == null || prompt.isBlank() || prompt.length > 600) {
            _message.value = "Выберите фото A и укажите задачу длиной 1–600 символов"
            return
        }
        val ticket = ++generation
        _plan.value = null
        photoA = a
        photoB = b
        _busy.value = true
        _message.value = "Получаю список MCP-инструментов и план от модели..."
        running = scope.launch {
            try {
                val parts = withContext(Dispatchers.IO) { uploadParts(a, b) }
                val proposed = RetrofitInstance.aiApi.agentPlan(parts.first,
                    prompt.trim().toRequestBody("text/plain".toMediaTypeOrNull()), parts.second)
                if (ticket == generation) {
                    _plan.value = proposed
                    _message.value = "План готов. Обработка НЕ выполнялась — проверьте метод и подтвердите."
                }
            } catch (exc: CancellationException) { throw exc }
            catch (exc: Exception) { if (ticket == generation) _message.value = describe(exc) }
            finally { if (ticket == generation) _busy.value = false }
        }
    }

    fun execute() {
        val proposal = _plan.value ?: run {
            _message.value = "Сначала запросите план"; return
        }
        val a = photoA ?: return
        if (_busy.value) return
        val b = photoB
        val ticket = ++generation
        _busy.value = true
        _message.value = "Выполняется ${proposal.nameRu} через MCP."
        running = scope.launch {
            try {
                val parts = withContext(Dispatchers.IO) { uploadParts(a, b) }
                val output = RetrofitInstance.aiApi.agentExecute(parts.first,
                    proposal.token.toRequestBody("text/plain".toMediaTypeOrNull()), parts.second)
                if (ticket == generation) {
                    if (!output.imageProcessed || proposal.toolName !in output.executedTools) {
                        throw IOException("MCP не подтвердил выполнение выбранного инструмента")
                    }
                    onResult(output, a, proposal)
                    if (ticket == generation) {
                        _plan.value = null
                        val resolution = if (output.downscaled) " Рабочее разрешение уменьшено до ${output.workingSize.joinToString("×")}." else ""
                        _message.value = "Результат получен и открыт.$resolution"
                    }
                }
            } catch (exc: CancellationException) { throw exc }
            catch (exc: Exception) { if (ticket == generation) _message.value = describe(exc) }
            finally { if (ticket == generation) _busy.value = false }
        }
    }

    private fun uploadParts(a: Uri, b: Uri?): Pair<MultipartBody.Part, MultipartBody.Part?> {
        fun part(name: String, uri: Uri): MultipartBody.Part = MultipartBody.Part.createFormData(
            name, "$name.jpg", readLimited(uri).toRequestBody("image/*".toMediaTypeOrNull()))
        return part("image", a) to b?.let { part("reference_image", it) }
    }

    private fun readLimited(uri: Uri): ByteArray =
        context.contentResolver.openInputStream(uri)?.use { stream ->
            val out = ByteArrayOutputStream()
            val buffer = ByteArray(64 * 1024)
            var total = 0
            while (true) {
                val amount = stream.read(buffer)
                if (amount < 0) break
                total += amount
                if (total > 12 * 1024 * 1024) throw IOException("Фото превышает 12 МиБ")
                out.write(buffer, 0, amount)
            }
            out.toByteArray()
        } ?: throw IOException("Исходная фотография недоступна")

    private fun describe(error: Exception): String {
        if (error is HttpException) {
            val json = runCatching { error.response()?.errorBody()?.string() }.getOrNull()
            val message = runCatching { JSONObject(json ?: "{}").optString("user_message") }.getOrNull()
            return message?.takeIf { it.isNotBlank() } ?: "Ошибка агента: HTTP ${error.code()}"
        }
        return error.message?.take(180) ?: "Проверьте Django, Ollama и MCP"
    }
}

package com.example.pc_vision.ai

import android.content.Context
import android.net.Uri
import com.example.pc_vision.network.AiStatusDto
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
import org.json.JSONArray
import org.json.JSONObject
import retrofit2.HttpException
import java.io.IOException
import java.io.ByteArrayOutputStream

/** S14 is advisory only. There are no tool invocations, image edits, or silent fallbacks. */
class AiChatCoordinator(private val context: Context, private val scope: CoroutineScope) {
    private val _messages = MutableStateFlow<List<AiChatTurn>>(emptyList())
    val messages: StateFlow<List<AiChatTurn>> = _messages
    private val _busy = MutableStateFlow(false)
    val busy: StateFlow<Boolean> = _busy
    private val _status = MutableStateFlow<AiStatusDto?>(null)
    val status: StateFlow<AiStatusDto?> = _status
    private val _notice = MutableStateFlow("Откройте AI-ассистент для проверки модели")
    val notice: StateFlow<String> = _notice
    private var activeRequest: Job? = null
    private var requestToken: Long = 0

    fun refreshStatus() {
        scope.launch {
            try {
                _status.value = RetrofitInstance.aiApi.aiStatus()
                _notice.value = if (_status.value?.available == true) "Модель готова к анализу"
                    else "Модель не скачана. На компьютере: ollama pull qwen3-vl:2b-instruct"
            } catch (exc: CancellationException) { throw exc }
            catch (exc: Exception) { _notice.value = "Ollama недоступна: ${explain(exc)}" }
        }
    }

    fun clear() {
        if (_busy.value) return
        _messages.value = emptyList()
        _notice.value = "Диалог очищен. Исходная фотография не изменена."
    }

    fun cancel() {
        requestToken++
        activeRequest?.cancel()
        _busy.value = false
        _notice.value = "Запрос отменён в приложении. Инференс на сервере может продолжаться."
    }

    fun resetForImageChange() {
        requestToken++
        activeRequest?.cancel()
        _busy.value = false
        _messages.value = emptyList()
        _notice.value = "Выбрано другое изображение. Диалог очищен для достоверного контекста."
    }

    fun send(prompt: String, imageUri: Uri?, referenceUri: Uri? = null) {
        val query = prompt.trim()
        if (_busy.value) return
        if (query.isBlank() || query.length > 2500) {
            _notice.value = "Введите запрос длиной от 1 до 2500 символов"; return
        }
        if (imageUri == null) {
            _notice.value = "Сначала выберите фотографию A на главном экране"; return
        }
        val preceding = AiChatHistory.recent(_messages.value)
        val thisRequest = ++requestToken
        _messages.value = _messages.value + AiChatTurn("user", query)
        _busy.value = true
        _notice.value = "Модель анализирует фотографию. Это может занять время."
        activeRequest = scope.launch {
            try {
                val image = withContext(Dispatchers.IO) { readImage(imageUri) }
                val reference = if (referenceUri != null) withContext(Dispatchers.IO) { readImage(referenceUri) } else null
                val history = JSONArray()
                preceding.forEach { turn ->
                    history.put(JSONObject().put("role", turn.role).put("content", turn.content.take(2500)))
                }
                val imagePart = MultipartBody.Part.createFormData(
                    "image", "pcvision_ai.jpg", image.toRequestBody("image/*".toMediaTypeOrNull())
                )
                val referencePart = reference?.let {
                    MultipartBody.Part.createFormData("reference_image", "pcvision_ai_b.jpg",
                        it.toRequestBody("image/*".toMediaTypeOrNull()))
                }
                val reply = RetrofitInstance.aiApi.aiChat(
                    imagePart,
                    query.toRequestBody("text/plain".toMediaTypeOrNull()),
                    history.toString().toRequestBody("text/plain".toMediaTypeOrNull()),
                    referencePart
                )
                if (thisRequest == requestToken) {
                    _messages.value = _messages.value + AiChatTurn("assistant", reply.reply)
                    _notice.value = "Модель: ${reply.model}. Методы CV не запускались."
                }
            } catch (exc: CancellationException) {
                if (thisRequest == requestToken) _messages.value = _messages.value.dropLast(1)
                throw exc
            } catch (exc: Exception) {
                // Avoid editing a newer conversation after an old request finishes late.
                if (thisRequest == requestToken) {
                    _messages.value = _messages.value.dropLast(1)
                    _notice.value = "Не удалось получить ответ: ${explain(exc)}"
                }
            } finally { if (thisRequest == requestToken) _busy.value = false }
        }
    }

    private fun readImage(uri: Uri): ByteArray =
        context.contentResolver.openInputStream(uri)?.use { stream ->
            val out = ByteArrayOutputStream()
            val buffer = ByteArray(64 * 1024)
            var total = 0
            while (true) {
                val count = stream.read(buffer)
                if (count < 0) break
                total += count
                if (total > 12 * 1024 * 1024) throw IOException("Фотография превышает 12 МиБ")
                out.write(buffer, 0, count)
            }
            out.toByteArray()
        } ?: throw IOException("Фотография недоступна")

    private fun explain(error: Exception): String {
        if (error is HttpException) {
            val body = runCatching { error.response()?.errorBody()?.string() }.getOrNull()
            val message = runCatching { JSONObject(body ?: "{}").optString("user_message") }.getOrNull()
            return message?.takeIf(String::isNotBlank) ?: "HTTP ${error.code()}"
        }
        return if (error is IOException) "Проверьте доступность Django и Ollama" else "Проверьте конфигурацию модели"
    }
}

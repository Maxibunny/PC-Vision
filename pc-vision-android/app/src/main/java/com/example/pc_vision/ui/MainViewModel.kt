package com.example.pc_vision.ui

import android.app.Application
import android.content.ContentResolver
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.util.Base64
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.example.pc_vision.network.RetrofitInstance
import com.example.pc_vision.network.ComponentMetrics
import com.example.pc_vision.network.ImageAnalysis
import com.example.pc_vision.network.ComparisonMetrics
import com.example.pc_vision.network.FeatureMetrics
import com.example.pc_vision.network.DocumentResult
import com.example.pc_vision.network.OcrResult
import com.example.pc_vision.network.PipelineStep
import com.example.pc_vision.network.dto.MethodDto
import com.example.pc_vision.utils.ImageSaver
import com.example.pc_vision.utils.decodeImagePreview
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.isActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody
import retrofit2.HttpException
import java.io.IOException
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.File
import java.io.FileOutputStream
import org.json.JSONObject
import com.example.pc_vision.history.HistoryVersion
import com.example.pc_vision.history.SavedPreset
import com.example.pc_vision.history.LocalHistoryStore
import com.example.pc_vision.history.HistoryNavigation
import java.util.UUID
import com.example.pc_vision.batch.BatchCoordinator
import com.example.pc_vision.batch.BatchItem
import com.example.pc_vision.batch.ServerBatchCoordinator
import com.example.pc_vision.network.ServerBatchDto

class MainViewModel(application: Application) : AndroidViewModel(application) {

    private val ai = com.example.pc_vision.ai.AiChatCoordinator(application, viewModelScope)
    val aiTurns = ai.messages
    val aiBusy = ai.busy
    val aiStatus = ai.status
    val aiNotice = ai.notice
    fun checkAiStatus() = ai.refreshStatus()
    fun sendAiPrompt(prompt: String) = ai.send(prompt, _selectedImageUri.value, _secondImageUri.value)
    fun clearAiChat() = ai.clear()
    fun cancelAiRequest() = ai.cancel()
    // S15: independent plan/approval state; S14 informational chat remains unchanged.
    private val agent = com.example.pc_vision.ai.AiAgentCoordinator(application, viewModelScope) { result, uri, proposal ->
        val bitmap = withContext(Dispatchers.Default) { decodeBase64ToBitmap(result.resultImage) }
            ?: throw IOException("MCP вернул повреждённое изображение")
        clearResultMetadata()
        _processedBase64.value = result.resultImage
        restoredPng = result.resultImage.startsWith("data:image/png;", ignoreCase = true)
        val parameters = proposal.parameters.mapValues { (_, v) -> v.toString() }
        val saved = tryArchive(uri, proposal.methodId, parameters, result.resultImage)
        _message.value = "AI через MCP: ${proposal.nameRu}" +
            (if (saved) " · версия в истории" else " · история не сохранена") +
            (if (result.downscaled) " · уменьшено до ${result.workingSize.joinToString("×")}" else "")
        _processedBitmap.value = bitmap
    }
    val agentPlan = agent.plan
    val agentBusy = agent.busy
    val agentNotice = agent.message
    fun proposeAiAction(prompt: String) = agent.propose(prompt, _selectedImageUri.value, _secondImageUri.value)
    fun applyAiAction() = agent.execute()
    fun cancelAiAction() = agent.cancel()


    // S16: signed 2–3 step workflow. Every accepted intermediate is archived.
    private val workflow = com.example.pc_vision.ai.AiWorkflowCoordinator(application, viewModelScope) { result, uri ->
        val bitmap = withContext(Dispatchers.Default) { decodeBase64ToBitmap(result.resultImage) }
            ?: throw IOException("MCP вернул повреждённый результат цепочки")
        clearResultMetadata()
        _processedBase64.value = result.resultImage
        restoredPng = result.resultImage.startsWith("data:image/png;", ignoreCase = true)
        val params = result.parameters.mapValues { (_, value) -> value.toString() }
        val saved = tryArchive(uri, result.methodId, params, result.resultImage)
        _processedBitmap.value = bitmap
        _message.value = "Шаг ${result.stepIndex + 1}/${result.totalSteps}: ${result.nameRu}" +
            (if (saved) " · сохранён в истории" else " · не удалось сохранить в истории")
    }
    val workflowPlan = workflow.plan
    val workflowBusy = workflow.busy
    val workflowNotice = workflow.notice
    val workflowLogs = workflow.logs
    val workflowPrevious = workflow.previous
    val workflowPreview = workflow.preview
    fun proposeAiWorkflow(prompt: String) = workflow.propose(prompt, _selectedImageUri.value)
    fun runAiWorkflowStep() = workflow.nextStep()
    fun cancelAiWorkflow() = workflow.cancel()

    // S17: separately installed ONNX models, not part of the 117 classical CV methods.
    private val neural = com.example.pc_vision.ai.NeuralCoordinator(application, viewModelScope) { result, uri, params ->
        val bitmap = withContext(Dispatchers.Default) { decodeBase64ToBitmap(result.processed) }
            ?: throw IOException("AI-модель вернула повреждённое изображение")
        clearResultMetadata()
        _processedBase64.value = result.processed
        restoredPng = true
        val saved = tryArchive(uri, result.methodId, params, result.processed)
        _processedBitmap.value = bitmap
        _message.value = "S17: ${result.methodId} · ${result.durationMs} мс" +
            (if (saved) " · результат сохранён в истории" else " · результат не записан в историю")
    }
    val neuralStatus = neural.status
    val neuralBusy = neural.busy
    val neuralNotice = neural.notice
    fun checkNeuralModels() = neural.refresh()
    fun runNeuralModel(methodId: String, params: Map<String, String>) =
        neural.run(methodId, params, _selectedImageUri.value)
    fun cancelNeuralModel() = neural.cancel()

    private val archive = LocalHistoryStore(application)
    private var currentSessionId: String = UUID.randomUUID().toString()
        set(value) {
            field = value
            _activeSessionId.value = value
        }
    private val _activeSessionId = MutableStateFlow(currentSessionId)
    val activeSessionId: StateFlow<String> = _activeSessionId
    private val _activeVersionId = MutableStateFlow<String?>(null)
    val activeVersionId: StateFlow<String?> = _activeVersionId
    private val _history = MutableStateFlow<List<HistoryVersion>>(emptyList())
    val history: StateFlow<List<HistoryVersion>> = _history
    private val _savedPresets = MutableStateFlow<List<SavedPreset>>(emptyList())
    val savedPresets: StateFlow<List<SavedPreset>> = _savedPresets
    private val _historyMessage = MutableStateFlow<String?>(null)
    val historyMessage: StateFlow<String?> = _historyMessage
    private var restoredPng = false

    // Independent S11 batch controller. Its successful items are the same durable HistoryVersion records.
    private val batchController = BatchCoordinator(application, archive, viewModelScope) { saved ->
        _history.value = _history.value + saved
    }
    val batchItems: StateFlow<List<BatchItem>> = batchController.items
    val isBatchRunning: StateFlow<Boolean> = batchController.running
    val isBatchImporting: StateFlow<Boolean> = batchController.importing
    val isBatchExporting: StateFlow<Boolean> = batchController.exporting
    val batchMessage: StateFlow<String?> = batchController.message

    fun addBatchGalleryImages(uris: List<Uri>) = batchController.enqueueGallery(uris)
    fun addBatchAssetImage(name: String) = batchController.enqueueAsset(name)
    fun removeBatchImage(id: String) = batchController.remove(id)
    fun clearBatch() = batchController.clear()
    fun cancelBatch() = batchController.cancel()
    fun startBatch(method: MethodDto?, parameters: Map<String, String>) =
        batchController.run(method, parameters)
    fun retryBatch(method: MethodDto?) = batchController.retry(method)
    fun exportBatchZip(destination: Uri) = batchController.exportZip(destination)

    // S11 durable queue persists on Django; last UUID survives Android restarts.
    private val serverBatch = ServerBatchCoordinator(application, viewModelScope)
    val serverBatchState: StateFlow<ServerBatchDto?> = serverBatch.state
    val serverBatchBusy: StateFlow<Boolean> = serverBatch.busy
    val serverBatchMessage: StateFlow<String?> = serverBatch.message
    fun submitServerBatch(method: MethodDto?, params: Map<String, String>) {
        if (batchController.running.value || batchController.importing.value) return
        serverBatch.submit(batchController.items.value, method, params)
    }
    fun refreshServerBatch() = serverBatch.refresh()
    fun cancelServerBatch() = serverBatch.cancel()
    fun retryServerBatch() = serverBatch.retry()
    fun exportServerBatchZip(uri: Uri) = serverBatch.exportZip(uri)

    private val _selectedImageUri = MutableStateFlow<Uri?>(null)
    val selectedImageUri: StateFlow<Uri?> = _selectedImageUri

    private val _secondImageUri = MutableStateFlow<Uri?>(null)
    /** Second image B for S08 paired-image methods. Never replaces source A. */
    val secondImageUri: StateFlow<Uri?> = _secondImageUri
    private val _secondImageSource = MutableStateFlow<String?>(null)
    /** Human-readable provenance: gallery or bundled sample. */
    val secondImageSource: StateFlow<String?> = _secondImageSource
    private var secondSelectionJob: Job? = null

    private val _processedBase64 = MutableStateFlow<String?>(null)
    private val _processedBitmap = MutableStateFlow<Bitmap?>(null)
    val processedBitmap: StateFlow<Bitmap?> = _processedBitmap

    private val _catalogMethods = MutableStateFlow<List<MethodDto>>(emptyList())
    val catalogMethods: StateFlow<List<MethodDto>> = _catalogMethods

    private val _componentMetrics = MutableStateFlow<ComponentMetrics?>(null)
    val componentMetrics: StateFlow<ComponentMetrics?> = _componentMetrics

    private val _featureMetrics = MutableStateFlow<FeatureMetrics?>(null)
    val featureMetrics: StateFlow<FeatureMetrics?> = _featureMetrics

    private val _comparison = MutableStateFlow<ComparisonMetrics?>(null)
    val comparison: StateFlow<ComparisonMetrics?> = _comparison

    private val _imageAnalysis = MutableStateFlow<ImageAnalysis?>(null)
    val imageAnalysis: StateFlow<ImageAnalysis?> = _imageAnalysis

    private val _documentResult = MutableStateFlow<DocumentResult?>(null)
    val documentResult: StateFlow<DocumentResult?> = _documentResult
    private val _ocrResult = MutableStateFlow<OcrResult?>(null)
    val ocrResult: StateFlow<OcrResult?> = _ocrResult

    private val _pipelineSteps = MutableStateFlow<List<PipelineStep>?>(null)
    val pipelineSteps: StateFlow<List<PipelineStep>?> = _pipelineSteps

    private var processingJob: Job? = null
    val processedBase64: StateFlow<String?> = _processedBase64

    private val _isLoading = MutableStateFlow(false)
    val isLoading: StateFlow<Boolean> = _isLoading

    private val _message = MutableStateFlow("")
    val message: StateFlow<String> = _message

    private val _isSavingResult = MutableStateFlow(false)
    val isSavingResult: StateFlow<Boolean> = _isSavingResult

    private val _saveResultMessage = MutableStateFlow<String?>(null)
    val saveResultMessage: StateFlow<String?> = _saveResultMessage

    private val _isBackendOnline = MutableStateFlow(false)
    val isBackendOnline: StateFlow<Boolean> = _isBackendOnline

    private val _backendStatusMessage = MutableStateFlow("Проверка backend...")
    val backendStatusMessage: StateFlow<String> = _backendStatusMessage

    init {
        checkBackendHealth()
        viewModelScope.launch {
            var previous: Pair<Uri?, Uri?>? = null
            combine(_selectedImageUri, _secondImageUri) { a, b -> a to b }.collect { pair ->
                if (previous != null && previous != pair) {
                    ai.resetForImageChange()
                    agent.resetForImageChange()
                    workflow.resetForImageChange()
                    neural.resetForImageChange()
                }
                previous = pair
            }
        }
        viewModelScope.launch {
            try {
                val loaded = withContext(Dispatchers.IO) { archive.versions() to archive.presets() }
                _history.value = loaded.first
                _savedPresets.value = loaded.second
            } catch (error: Exception) {
                _historyMessage.value = error.message ?: "Ошибка чтения истории"
            }
        }
    }

    fun checkBackendHealth() {
        viewModelScope.launch {
            try {
                _backendStatusMessage.value = "Проверка backend..."
                RetrofitInstance.api.health()
                _catalogMethods.value = try {
                    RetrofitInstance.api.methods().methods
                } catch (_: Exception) { emptyList() }
                _isBackendOnline.value = true
                _backendStatusMessage.value = "Backend подключен"
            } catch (e: Exception) {
                _isBackendOnline.value = false
                _backendStatusMessage.value =
                    "Backend не подключен. Запустите 02_START_DJANGO.cmd на компьютере"
            }
        }
    }

    /** Photo Picker URI -> bounded private cached file, independent of provider permissions. */
    private suspend fun importGalleryImage(uri: Uri, prefix: String): Uri = withContext(Dispatchers.IO) {
        val app = getApplication<Application>()
        val extension = when (app.contentResolver.getType(uri)?.lowercase()) {
            "image/png" -> ".png"
            "image/webp" -> ".webp"
            else -> ".jpg"
        }
        val target = File.createTempFile(prefix, extension, app.cacheDir)
        try {
            app.contentResolver.openInputStream(uri)?.use { input ->
                FileOutputStream(target).use { output ->
                    val buffer = ByteArray(64 * 1024)
                    var count = 0L
                    while (true) {
                        val read = input.read(buffer)
                        if (read < 0) break
                        count += read
                        if (count > 12L * 1024 * 1024) {
                            throw IOException("Изображение больше 12 МиБ")
                        }
                        output.write(buffer, 0, read)
                    }
                }
            } ?: throw IOException("Не удалось прочитать фотографию")
            Uri.fromFile(target)
        } catch (error: Exception) {
            target.delete()
            throw error
        }
    }

    fun setSelectedGalleryImage(uri: Uri) {
        processingJob?.cancel()
        _isLoading.value = false
        viewModelScope.launch {
            try {
                _selectedImageUri.value = importGalleryImage(uri, "pcvision_gallery_")
                currentSessionId = UUID.randomUUID().toString()
                _activeVersionId.value = null
                _processedBase64.value = null
                _componentMetrics.value = null
                _featureMetrics.value = null
                _imageAnalysis.value = null
                _comparison.value = null
                _documentResult.value = null
                _ocrResult.value = null
                _pipelineSteps.value = null
                _processedBitmap.value = null
                _saveResultMessage.value = null
                _message.value = "Фото A из галереи выбрано"
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _message.value = "Ошибка выбора фотографии: ${error.message}"
            }
        }
    }

    /** Bundled sample -> private cache. Also used for B, without touching A. */
    private suspend fun importBundledImage(fileName: String, prefix: String): Uri =
        withContext(Dispatchers.IO) {
            val app = getApplication<Application>()
            val suffix = fileName.substringAfterLast('.', "").lowercase()
            val allowed = suffix in setOf("jpg", "jpeg", "png", "webp") &&
                '/' !in fileName && '\\' !in fileName &&
                app.assets.list("sprite")?.contains(fileName) == true
            require(allowed) { "Изображение отсутствует в assets/sprite" }

            val target = File.createTempFile(prefix, ".$suffix", app.cacheDir)
            try {
                app.assets.open("sprite/$fileName").use { input ->
                    FileOutputStream(target).use { output ->
                        val buffer = ByteArray(64 * 1024)
                        var count = 0L
                        while (true) {
                            val read = input.read(buffer)
                            if (read < 0) break
                            count += read
                            if (count > 12L * 1024 * 1024) {
                                throw IOException("Изображение больше 12 МиБ")
                            }
                            output.write(buffer, 0, read)
                        }
                    }
                }
                Uri.fromFile(target)
            } catch (error: Exception) {
                target.delete()
                throw error
            }
        }

    /** Shared import pipeline for B. Only the newest selection is applied. */
    private fun chooseSecondImage(source: String, load: suspend () -> Uri) {
        secondSelectionJob?.cancel()
        processingJob?.cancel()
        _isLoading.value = false
        secondSelectionJob = viewModelScope.launch {
            try {
                val imported = load()
                _secondImageUri.value = imported
                _secondImageSource.value = source
                _processedBase64.value = null
                _processedBitmap.value = null
                _componentMetrics.value = null
                _featureMetrics.value = null
                _imageAnalysis.value = null
                _comparison.value = null
                _documentResult.value = null
                _ocrResult.value = null
                _pipelineSteps.value = null
                _saveResultMessage.value = null
                _message.value = "Фото B: $source"
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _message.value = "Ошибка выбора фотографии B: ${error.message}"
            }
        }
    }

    fun setSecondGalleryImage(uri: Uri) = chooseSecondImage("Галерея телефона") {
        importGalleryImage(uri, "pcvision_pair_")
    }

    fun setSecondAssetImage(fileName: String) = chooseSecondImage("Встроенное изображение: $fileName") {
        importBundledImage(fileName, "pcvision_asset_b_")
    }

    /** Clears B from either source; never clears A. */
    fun clearSecondGalleryImage() {
        secondSelectionJob?.cancel()
        processingJob?.cancel()
        _isLoading.value = false
        _secondImageUri.value = null
        _secondImageSource.value = null
        _processedBase64.value = null
        _processedBitmap.value = null
        _componentMetrics.value = null
        _featureMetrics.value = null
        _imageAnalysis.value = null
        _comparison.value = null
        _documentResult.value = null
        _ocrResult.value = null
        _pipelineSteps.value = null
        _saveResultMessage.value = null
        _message.value = "Фотография B убрана"
    }

    fun setSelectedAssetImage(fileName: String) {
        processingJob?.cancel()
        _isLoading.value = false
        viewModelScope.launch {
            try {
                _selectedImageUri.value = importBundledImage(fileName, "pcvision_asset_a_")
                currentSessionId = UUID.randomUUID().toString()
                _activeVersionId.value = null
                _processedBase64.value = null
                _componentMetrics.value = null
                _featureMetrics.value = null
                _imageAnalysis.value = null
                _comparison.value = null
                _documentResult.value = null
                _ocrResult.value = null
                _pipelineSteps.value = null
                _processedBitmap.value = null
                _saveResultMessage.value = null
                _message.value = "Фото A: встроенное изображение $fileName"
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _message.value = "Ошибка выбора изображения: ${error.message}"
            }
        }
    }

    fun processImage(
        method: String,
        rsrcHex: String = "#808080",
        rdstHex: String = "#FFA0A0A0",
        colorPairs: String = "",
        gamma: String = "0.7",
        blurRadius: String = "2.0",
        strength: String = "1.0",
        sigma: String = "80.0",
        grayRWeight: String = "0.299",
        grayGWeight: String = "0.587",
        grayBWeight: String = "0.114",
        grayNormalize: Boolean = true,
        grayMode: String = "average",
        grayInvert: Boolean = false,

        contrastMode: String = "auto",
        contrastPerChannel: Boolean = false,
        contrastInMin: String = "0",
        contrastInMax: String = "255",
        contrastOutMin: String = "0",
        contrastOutMax: String = "255",
        contrastClipLow: String = "0",
        contrastClipHigh: String = "0",
        contrastInvert: Boolean = false,

        gammaGain: String = "1.0",
        gammaOffset: String = "0.0",
        gammaChannel: String = "all",
        gammaInvert: Boolean = false,

        grayWorldStrength: String = "1.0",
        grayWorldMaxGain: String = "3.0",
        grayWorldStatistic: String = "mean",
        grayWorldPreserveLuminance: Boolean = true
    ) {
        val uri = _selectedImageUri.value ?: run {
            _message.value = "Сначала выбери изображение"
            return
        }

        processingJob?.cancel()
        processingJob = viewModelScope.launch {
            _isLoading.value = true
            _message.value = "Обработка..."
            _saveResultMessage.value = null

            try {
                val file = withContext(Dispatchers.IO) { uriToFile(getApplication<Application>().contentResolver, uri) }
                val requestFile = file.asRequestBody("image/*".toMediaTypeOrNull())

                val imagePart = MultipartBody.Part.createFormData(
                    name = "image",
                    filename = file.name,
                    body = requestFile
                )

                val methodPart = textPart(method)

                val gammaPart = when (method) {
                    "gamma_correction" -> textPart(gamma)
                    else -> null
                }

                val radiusPart = when (method) {
                    "blur" -> textPart(blurRadius)
                    else -> null
                }

                val rsrcPart = when (method) {
                    "color_correction" -> textPart(hexToRgbCsv(rsrcHex))
                    else -> null
                }

                val rdstPart = when (method) {
                    "color_correction" -> textPart(hexToRgbCsv(rdstHex))
                    else -> null
                }

                val colorPairsPart = when {
                    method == "color_correction" && colorPairs.isNotBlank() -> textPart(colorPairs)
                    else -> null
                }

                val strengthPart = when (method) {
                    "color_correction" -> textPart(strength)
                    else -> null
                }

                val sigmaPart = when (method) {
                    "color_correction" -> textPart(sigma)
                    else -> null
                }

                val grayRWeightPart = when (method) {
                    "grayscale_weighted" -> textPart(grayRWeight)
                    else -> null
                }

                val grayGWeightPart = when (method) {
                    "grayscale_weighted" -> textPart(grayGWeight)
                    else -> null
                }

                val grayBWeightPart = when (method) {
                    "grayscale_weighted" -> textPart(grayBWeight)
                    else -> null
                }

                val grayNormalizePart = when (method) {
                    "grayscale_weighted" -> textPart(if (grayNormalize) "true" else "false")
                    else -> null
                }

                val grayModePart = when (method) {
                    "grayscale_average" -> textPart(grayMode)
                    else -> null
                }

                val grayInvertPart = when (method) {
                    "grayscale_weighted", "grayscale_average" -> textPart(if (grayInvert) "true" else "false")
                    else -> null
                }

                val contrastModePart = when (method) {
                    "linear_contrast" -> textPart(contrastMode)
                    else -> null
                }

                val contrastPerChannelPart = when (method) {
                    "linear_contrast" -> textPart(if (contrastPerChannel) "true" else "false")
                    else -> null
                }

                val contrastInMinPart = when (method) {
                    "linear_contrast" -> textPart(contrastInMin)
                    else -> null
                }

                val contrastInMaxPart = when (method) {
                    "linear_contrast" -> textPart(contrastInMax)
                    else -> null
                }

                val contrastOutMinPart = when (method) {
                    "linear_contrast" -> textPart(contrastOutMin)
                    else -> null
                }

                val contrastOutMaxPart = when (method) {
                    "linear_contrast" -> textPart(contrastOutMax)
                    else -> null
                }

                val contrastClipLowPart = when (method) {
                    "linear_contrast" -> textPart(contrastClipLow)
                    else -> null
                }

                val contrastClipHighPart = when (method) {
                    "linear_contrast" -> textPart(contrastClipHigh)
                    else -> null
                }

                val contrastInvertPart = when (method) {
                    "linear_contrast" -> textPart(if (contrastInvert) "true" else "false")
                    else -> null
                }

                val gammaGainPart = when (method) {
                    "gamma_correction" -> textPart(gammaGain)
                    else -> null
                }

                val gammaOffsetPart = when (method) {
                    "gamma_correction" -> textPart(gammaOffset)
                    else -> null
                }

                val gammaChannelPart = when (method) {
                    "gamma_correction" -> textPart(gammaChannel)
                    else -> null
                }

                val gammaInvertPart = when (method) {
                    "gamma_correction" -> textPart(if (gammaInvert) "true" else "false")
                    else -> null
                }

                val grayWorldStrengthPart = when (method) {
                    "gray_world" -> textPart(grayWorldStrength)
                    else -> null
                }

                val grayWorldMaxGainPart = when (method) {
                    "gray_world" -> textPart(grayWorldMaxGain)
                    else -> null
                }

                val grayWorldStatisticPart = when (method) {
                    "gray_world" -> textPart(grayWorldStatistic)
                    else -> null
                }

                val grayWorldPreserveLuminancePart = when (method) {
                    "gray_world" -> textPart(if (grayWorldPreserveLuminance) "true" else "false")
                    else -> null
                }

                val response = RetrofitInstance.api.processImage(
                    image = imagePart,
                    method = methodPart,
                    gamma = gammaPart,
                    radius = radiusPart,
                    rsrc = rsrcPart,
                    rdst = rdstPart,
                    colorPairs = colorPairsPart,
                    strength = strengthPart,
                    sigma = sigmaPart,
                    grayRWeight = grayRWeightPart,
                    grayGWeight = grayGWeightPart,
                    grayBWeight = grayBWeightPart,
                    grayNormalize = grayNormalizePart,
                    grayMode = grayModePart,
                    grayInvert = grayInvertPart,
                    contrastMode = contrastModePart,
                    contrastPerChannel = contrastPerChannelPart,
                    contrastInMin = contrastInMinPart,
                    contrastInMax = contrastInMaxPart,
                    contrastOutMin = contrastOutMinPart,
                    contrastOutMax = contrastOutMaxPart,
                    contrastClipLow = contrastClipLowPart,
                    contrastClipHigh = contrastClipHighPart,
                    contrastInvert = contrastInvertPart,
                    gammaGain = gammaGainPart,
                    gammaOffset = gammaOffsetPart,
                    gammaChannel = gammaChannelPart,
                    gammaInvert = gammaInvertPart,
                    grayWorldStrength = grayWorldStrengthPart,
                    grayWorldMaxGain = grayWorldMaxGainPart,
                    grayWorldStatistic = grayWorldStatisticPart,
                    grayWorldPreserveLuminance = grayWorldPreserveLuminancePart
                )

                _processedBitmap.value = withContext(Dispatchers.Default) { decodeBase64ToBitmap(response.processed) }
                    ?: throw IOException("Сервер вернул некорректное изображение")
                _processedBase64.value = response.processed
                restoredPng = response.processed.startsWith("data:image/png;", ignoreCase = true)
                _componentMetrics.value = response.metrics
                _featureMetrics.value = response.featureMetrics
                _imageAnalysis.value = response.analysis
                _comparison.value = response.comparison
                _documentResult.value = response.document
                _ocrResult.value = response.ocr
                _pipelineSteps.value = response.pipelineSteps
                _isBackendOnline.value = true
                _backendStatusMessage.value = "Backend подключен"
                val legacyParams = when (method) {
                    "gamma_correction" -> mapOf("gamma" to gamma, "gamma_gain" to gammaGain,
                        "gamma_offset" to gammaOffset, "gamma_channel" to gammaChannel,
                        "gamma_invert" to gammaInvert.toString())
                    "blur" -> mapOf("radius" to blurRadius)
                    "grayscale_weighted" -> mapOf("gray_r_weight" to grayRWeight,
                        "gray_g_weight" to grayGWeight, "gray_b_weight" to grayBWeight,
                        "gray_normalize" to grayNormalize.toString(), "gray_invert" to grayInvert.toString())
                    "grayscale_average" -> mapOf("gray_mode" to grayMode, "gray_invert" to grayInvert.toString())
                    "linear_contrast" -> mapOf("contrast_mode" to contrastMode,
                        "contrast_per_channel" to contrastPerChannel.toString(),
                        "contrast_in_min" to contrastInMin, "contrast_in_max" to contrastInMax,
                        "contrast_out_min" to contrastOutMin, "contrast_out_max" to contrastOutMax,
                        "contrast_clip_low" to contrastClipLow, "contrast_clip_high" to contrastClipHigh,
                        "contrast_invert" to contrastInvert.toString())
                    "gray_world" -> mapOf("gray_world_strength" to grayWorldStrength,
                        "gray_world_max_gain" to grayWorldMaxGain,
                        "gray_world_statistic" to grayWorldStatistic,
                        "gray_world_preserve_luminance" to grayWorldPreserveLuminance.toString())
                    "color_correction" -> mapOf("Rsrc" to hexToRgbCsv(rsrcHex),
                        "Rdst" to hexToRgbCsv(rdstHex), "color_pairs" to colorPairs,
                        "strength" to strength, "sigma" to sigma)
                    else -> emptyMap()
                }
                val saved = tryArchive(uri, method, legacyParams, response.processed)
                _message.value = if (saved) "Готово: ${response.method} · сохранено в историю"
                    else "Готово: ${response.method} · история не сохранена"

            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _processedBase64.value = null
                _componentMetrics.value = null
                _featureMetrics.value = null
                _imageAnalysis.value = null
                _comparison.value = null
                _documentResult.value = null
                _ocrResult.value = null
                _pipelineSteps.value = null
                _processedBitmap.value = null
                if (e is IOException) _isBackendOnline.value = false

                val rawMessage = if (e is HttpException) {
                    "HTTP ${e.code()}: " + (e.response()?.errorBody()?.string()?.take(250) ?: "ошибка")
                } else e.message ?: "неизвестно"

                _message.value = if (
                    rawMessage.contains("failed to connect", ignoreCase = true) ||
                    rawMessage.contains("10.0.2.2", ignoreCase = true) ||
                    rawMessage.contains("timeout", ignoreCase = true)
                ) {
                    "Ошибка подключения к Django. Проверьте 02_START_DJANGO.cmd"
                } else {
                    "Ошибка: $rawMessage"
                }
            } finally {
                _isLoading.value = false
            }
        }
    }

    /** Failing to archive must never discard a successfully processed image. */
    private suspend fun tryArchive(
        uri: Uri, methodId: String, params: Map<String, String>, result: String
    ): Boolean {
        return try {
            val specTitle = _catalogMethods.value.firstOrNull { it.methodId == methodId }?.nameRu
                ?: methodId
            val entry = withContext(Dispatchers.IO) {
                archive.append(uri, currentSessionId, _activeVersionId.value,
                    methodId, specTitle, params, result)
            }
            _history.value = _history.value + entry
            _activeVersionId.value = entry.id
            _historyMessage.value = null
            true
        } catch (error: Exception) {
            _historyMessage.value = "Не удалось сохранить версию: ${error.message}"
            false
        }
    }

    fun openHistoryVersion(id: String) {
        processingJob?.cancel()
        viewModelScope.launch {
            val record = _history.value.firstOrNull { it.id == id } ?: return@launch
            try {
                val bitmap = withContext(Dispatchers.IO) {
                    decodeImagePreview(getApplication<Application>().contentResolver,
                        Uri.fromFile(archive.resultFile(record)), maxSide = 1600)
                        ?: throw IOException("Файл результата недоступен")
                }
                currentSessionId = record.sessionId
                _selectedImageUri.value = Uri.fromFile(archive.sourceFile(record))
                _processedBitmap.value = bitmap
                _processedBase64.value = null
                restoredPng = record.isPng
                _activeVersionId.value = record.id
                clearResultMetadata()
                _message.value = "Открыта версия: ${record.title}"
                _historyMessage.value = null
            } catch (error: Exception) {
                _historyMessage.value = "Не удалось открыть версию: ${error.message}"
            }
        }
    }

    fun openHistoryOriginal(sessionId: String) {
        processingJob?.cancel()
        val entry = _history.value.firstOrNull { it.sessionId == sessionId } ?: return
        val source = archive.sourceFile(entry)
        if (!source.isFile) { _historyMessage.value = "Оригинал отсутствует"; return }
        currentSessionId = sessionId
        _activeVersionId.value = null
        _selectedImageUri.value = Uri.fromFile(source)
        _processedBitmap.value = null
        _processedBase64.value = null
        clearResultMetadata()
        _message.value = "Открыт оригинал; версии истории сохранены"
    }

    fun historyUndo() {
        val current = _activeVersionId.value ?: return
        val entry = _history.value.firstOrNull { it.id == current } ?: return
        val parent = HistoryNavigation.undoId(current, _history.value)
        if (parent == null) openHistoryOriginal(entry.sessionId)
        else openHistoryVersion(parent)
    }

    fun historyRedo() {
        val session = currentSessionId
        val child = HistoryNavigation.redoId(_activeVersionId.value, session, _history.value)
        if (child != null) openHistoryVersion(child)
    }

    fun toggleHistoryFavorite(id: String) {
        viewModelScope.launch {
            try {
                _history.value = withContext(Dispatchers.IO) { archive.toggleFavorite(id) }
            } catch (error: Exception) { _historyMessage.value = error.message }
        }
    }

    fun deleteHistoryVersion(id: String) {
        viewModelScope.launch {
            try {
                if (_activeVersionId.value == id) {
                    // Detach the active image before deleting its last backing file.
                    _activeVersionId.value = null
                    _selectedImageUri.value = null
                    _processedBitmap.value = null
                    _processedBase64.value = null
                    clearResultMetadata()
                }
                _history.value = withContext(Dispatchers.IO) { archive.deleteVersion(id) }
                _historyMessage.value = "Версия удалена"
            } catch (error: Exception) { _historyMessage.value = error.message }
        }
    }

    fun saveHistoryPreset(id: String, name: String) {
        val entry = _history.value.firstOrNull { it.id == id } ?: return
        viewModelScope.launch {
            try {
                _savedPresets.value = withContext(Dispatchers.IO) {
                    archive.savePreset(name, entry.methodId, entry.parameters)
                }
                _historyMessage.value = "Пресет сохранён"
            } catch (error: Exception) {
                _historyMessage.value = "Пресет не сохранён: ${error.message}"
            }
        }
    }

    fun deleteHistoryPreset(id: String) {
        viewModelScope.launch {
            try { _savedPresets.value = withContext(Dispatchers.IO) { archive.deletePreset(id) } }
            catch (error: Exception) { _historyMessage.value = error.message }
        }
    }

    private fun clearResultMetadata() {
        _componentMetrics.value = null
        _featureMetrics.value = null
        _imageAnalysis.value = null
        _comparison.value = null
        _documentResult.value = null
        _ocrResult.value = null
        _pipelineSteps.value = null
        _saveResultMessage.value = null
    }

    fun notifySavePermissionDenied() {
        _saveResultMessage.value = "Для сохранения на Android 7–9 нужен доступ к памяти"
    }

    fun saveProcessedImageToGallery(context: Context) {
        val bitmapToSave = _processedBitmap.value
        val archived = _history.value.firstOrNull { it.id == _activeVersionId.value }

        if (bitmapToSave == null) {
            _saveResultMessage.value = "Нет результата для сохранения"
            return
        }

        viewModelScope.launch {
            _isSavingResult.value = true
            _saveResultMessage.value = null

            // Сервер возвращает PNG для результатов с alpha; нельзя терять его в JPEG.
            val preserveAlpha = restoredPng
            val extension = if (preserveAlpha) "png" else "jpg"
            val success = withContext(Dispatchers.IO) {
                try {
                    val name = "pc_vision_${System.currentTimeMillis()}.$extension"
                    if (archived != null && archive.resultFile(archived).isFile) {
                        ImageSaver.saveFileToGallery(
                            context = context,
                            source = archive.resultFile(archived),
                            displayName = name,
                            preserveAlpha = archived.isPng
                        )
                    } else {
                        ImageSaver.saveBitmapToGallery(
                            context = context,
                            bitmap = bitmapToSave,
                            displayName = name,
                            preserveAlpha = preserveAlpha
                        )
                    }
                } catch (e: Exception) {
                    e.printStackTrace()
                    false
                }
            }

            _isSavingResult.value = false

            _saveResultMessage.value = if (success) {
                "Результат сохранён в галерею"
            } else {
                "Не удалось сохранить результат"
            }
        }
    }

    private fun decodeBase64ToBitmap(base64Image: String): Bitmap? {
        return try {
            val pureBase64 = if (base64Image.contains(",")) {
                base64Image.substringAfter(",")
            } else {
                base64Image
            }

            val bytes = Base64.decode(pureBase64, Base64.DEFAULT)
            BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
        } catch (e: Exception) {
            e.printStackTrace()
            null
        }
    }

    private fun textPart(value: String): RequestBody {
        return value.toRequestBody("text/plain".toMediaTypeOrNull())
    }

    private fun hexToRgbCsv(hex: String): String {
        return try {
            val normalized = hex.removePrefix("#")
            val rgb = if (normalized.length == 8) {
                normalized.substring(2)
            } else {
                normalized
            }

            val r = rgb.substring(0, 2).toInt(16)
            val g = rgb.substring(2, 4).toInt(16)
            val b = rgb.substring(4, 6).toInt(16)

            "$r,$g,$b"
        } catch (_: Exception) {
            "128,128,128"
        }
    }

    private fun uriToFile(contentResolver: ContentResolver, uri: Uri): File {
        if (uri.scheme == "file") {
            val file = File(uri.path ?: throw IllegalStateException("Некорректный путь файла"))
            if (file.exists()) return file
        }

        val inputStream = contentResolver.openInputStream(uri)
            ?: throw IllegalStateException("Не удалось открыть файл")

        val tempFile = File.createTempFile(
            "upload_",
            ".jpg",
            getApplication<Application>().cacheDir
        )

        FileOutputStream(tempFile).use { output ->
            inputStream.use { input ->
                input.copyTo(output)
            }
        }

        return tempFile
    }

    /** Новый путь S01: параметры из каталога без новых Retrofit-аргументов. */
    fun processDynamicMethod(methodId: String, parameters: Map<String, String>) {
        val uri = _selectedImageUri.value ?: run {
            _message.value = "Сначала выберите изображение"
            return
        }
        processingJob?.cancel()
        processingJob = viewModelScope.launch {
            _isLoading.value = true
            _message.value = "Обработка..."
            _saveResultMessage.value = null
            try {
                val file = withContext(Dispatchers.IO) {
                    uriToFile(getApplication<Application>().contentResolver, uri)
                }
                val imagePart = MultipartBody.Part.createFormData(
                    "image", file.name, file.asRequestBody("image/*".toMediaTypeOrNull())
                )
                // Пользователь может ввести 0,75, а серверный float ожидает 0.75.
                val numericKeys = _catalogMethods.value.firstOrNull { it.methodId == methodId }
                    ?.parameters?.filter { it.type == "float" || it.type == "integer" }
                    ?.map { it.key }?.toSet() ?: emptySet()
                val normalized = parameters.mapValues { (key, value) ->
                    if (key in numericKeys) value.replace(',', '.') else value
                }
                val fields = (normalized + ("method" to methodId)).mapValues { textPart(it.value) }
                val isPair = _catalogMethods.value.firstOrNull { it.methodId == methodId }
                    ?.inputTypes?.contains("REFERENCE_IMAGE") == true
                val secondPart = if (isPair) {
                    val secondUri = _secondImageUri.value
                        ?: throw IllegalArgumentException("Выберите вторую фотографию B")
                    val secondFile = withContext(Dispatchers.IO) {
                        uriToFile(getApplication<Application>().contentResolver, secondUri)
                    }
                    MultipartBody.Part.createFormData(
                        "reference_image", secondFile.name,
                        secondFile.asRequestBody("image/*".toMediaTypeOrNull())
                    )
                } else null
                val response = RetrofitInstance.api.processImageDynamic(imagePart, secondPart, fields)
                val bitmap = withContext(Dispatchers.Default) { decodeBase64ToBitmap(response.processed) }
                    ?: throw IOException("Сервер вернул некорректное изображение")
                _processedBase64.value = response.processed
                restoredPng = response.processed.startsWith("data:image/png;", ignoreCase = true)
                _componentMetrics.value = response.metrics
                _featureMetrics.value = response.featureMetrics
                _imageAnalysis.value = response.analysis
                _comparison.value = response.comparison
                _documentResult.value = response.document
                _ocrResult.value = response.ocr
                _pipelineSteps.value = response.pipelineSteps
                _processedBitmap.value = bitmap
                _isBackendOnline.value = true
                val saved = tryArchive(uri, methodId, normalized, response.processed)
                _message.value = if (saved) "Готово: ${response.method} · сохранено в историю"
                    else "Готово: ${response.method} · история не сохранена"
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _processedBase64.value = null
                _componentMetrics.value = null
                _featureMetrics.value = null
                _imageAnalysis.value = null
                _comparison.value = null
                _documentResult.value = null
                _ocrResult.value = null
                _pipelineSteps.value = null
                _processedBitmap.value = null
                if (e is IOException) _isBackendOnline.value = false
                val details = if (e is HttpException) {
                    val body = runCatching { e.response()?.errorBody()?.string() }.getOrNull()
                    val serverMessage = runCatching {
                        JSONObject(body ?: "{}").optString("user_message")
                    }.getOrNull().orEmpty()
                    serverMessage.ifBlank { "HTTP ${e.code()}" }
                } else e.message.orEmpty()
                _message.value = "Ошибка обработки: $details"
            } finally {
                _isLoading.value = false
            }
        }
    }
}

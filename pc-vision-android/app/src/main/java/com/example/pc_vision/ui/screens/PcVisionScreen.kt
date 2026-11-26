package com.example.pc_vision.ui.screens

import android.graphics.Bitmap
import android.net.Uri
import androidx.compose.animation.AnimatedContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.produceState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.platform.LocalContext
import com.example.pc_vision.ui.components.AssetImagePickerDialog
import com.example.pc_vision.utils.decodeImagePreview
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import com.example.pc_vision.network.dto.MethodDto
import com.example.pc_vision.network.ComponentMetrics
import com.example.pc_vision.network.ImageAnalysis
import com.example.pc_vision.network.ComparisonMetrics
import com.example.pc_vision.history.HistoryVersion
import com.example.pc_vision.history.SavedPreset
import com.example.pc_vision.batch.BatchItem
import com.example.pc_vision.network.ServerBatchDto
import com.example.pc_vision.network.FeatureMetrics
import com.example.pc_vision.network.DocumentResult
import com.example.pc_vision.network.OcrResult
import com.example.pc_vision.network.PipelineStep
import com.example.pc_vision.network.AiStatusDto
import com.example.pc_vision.ai.AiChatTurn
import com.example.pc_vision.network.AiAgentPlanDto
import com.example.pc_vision.network.AiWorkflowPlanDto
import com.example.pc_vision.network.AiWorkflowLogEntry
import com.example.pc_vision.network.NeuralStatusDto

/** Координатор: состояние, маршрутизация и вызовы экранов. Без разметки экранов. */
private enum class AssetPickerTarget { PHOTO_A, PHOTO_B, BATCH }
@Composable
fun PcVisionScreen(
    neuralStatus: NeuralStatusDto? = null,
    neuralBusy: Boolean = false,
    neuralNotice: String = "",
    onNeuralRefresh: () -> Unit = {},
    onNeuralRun: (String, Map<String, String>) -> Unit = { _, _ -> },
    onNeuralCancel: () -> Unit = {},
    aiTurns: List<AiChatTurn> = emptyList(),
    aiBusy: Boolean = false,
    aiStatus: AiStatusDto? = null,
    aiNotice: String = "",
    onAiRefresh: () -> Unit = {},
    onAiSend: (String) -> Unit = {},
    onAiClear: () -> Unit = {},
    onAiCancel: () -> Unit = {},
    agentPlan: AiAgentPlanDto? = null,
    agentBusy: Boolean = false,
    agentNotice: String = "",
    onAgentPropose: (String) -> Unit = {},
    onAgentExecute: () -> Unit = {},
    onAgentCancel: () -> Unit = {},
    workflowPlan: AiWorkflowPlanDto? = null,
    workflowBusy: Boolean = false,
    workflowNotice: String = "",
    workflowLogs: List<AiWorkflowLogEntry> = emptyList(),
    workflowPrevious: Bitmap? = null,
    workflowPreview: Bitmap? = null,
    onWorkflowPropose: (String) -> Unit = {},
    onWorkflowNext: () -> Unit = {},
    onWorkflowCancel: () -> Unit = {},
    selectedImageUri: Uri?,
    secondImageUri: Uri?,
    secondImageSource: String?,
    onPickSecondAssetImage: (String) -> Unit,
    onPickSecondGalleryImage: () -> Unit,
    onClearSecondGalleryImage: () -> Unit,
    processedBitmap: Bitmap?,
    componentMetrics: ComponentMetrics? = null,
    imageAnalysis: ImageAnalysis? = null,
    comparison: ComparisonMetrics? = null,
    history: List<HistoryVersion> = emptyList(),
    savedPresets: List<SavedPreset> = emptyList(),
    activeVersionId: String? = null,
    activeSessionId: String = "",
    historyMessage: String? = null,
    batchItems: List<BatchItem> = emptyList(),
    batchRunning: Boolean = false,
    batchImporting: Boolean = false,
    batchExporting: Boolean = false,
    batchMessage: String? = null,
    serverBatchState: ServerBatchDto? = null,
    serverBatchBusy: Boolean = false,
    serverBatchMessage: String? = null,
    onServerBatchSubmit: (MethodDto?, Map<String, String>) -> Unit = { _, _ -> },
    onServerBatchRefresh: () -> Unit = {},
    onServerBatchCancel: () -> Unit = {},
    onServerBatchRetry: () -> Unit = {},
    onServerBatchExport: () -> Unit = {},
    onPickBatchGallery: () -> Unit = {},
    onPickBatchAsset: (String) -> Unit = {},
    onBatchStart: (MethodDto?, Map<String, String>) -> Unit = { _, _ -> },
    onBatchRetry: (MethodDto?) -> Unit = {},
    onBatchCancel: () -> Unit = {},
    onBatchRemove: (String) -> Unit = {},
    onBatchClear: () -> Unit = {},
    onBatchExportZip: () -> Unit = {},
    onHistoryOpen: (String) -> Unit = {},
    onHistoryOriginal: (String) -> Unit = {},
    onHistoryUndo: () -> Unit = {},
    onHistoryRedo: () -> Unit = {},
    onHistoryFavorite: (String) -> Unit = {},
    onHistoryDeleteVersion: (String) -> Unit = {},
    onHistorySavePreset: (String, String) -> Unit = { _, _ -> },
    onHistoryDeletePreset: (String) -> Unit = {},
    featureMetrics: FeatureMetrics? = null,
    documentResult: DocumentResult? = null,
    ocrResult: OcrResult? = null,
    pipelineSteps: List<PipelineStep>? = null,
    methodCatalog: List<MethodDto>,
    onProcessDynamicMethod: (String, Map<String, String>) -> Unit,
    isLoading: Boolean,
    message: String,
    isSavingResult: Boolean,
    saveResultMessage: String?,
    isBackendOnline: Boolean,
    backendStatusMessage: String,
    onCheckBackend: () -> Unit,
    onSelectAssetImage: (String) -> Unit,
    onPickGalleryImage: () -> Unit,
    onProcessMethod: (
        method: String,
        rsrcHex: String,
        rdstHex: String,
        colorPairs: String,
        gamma: String,
        blurRadius: String,
        strength: String,
        sigma: String,
        grayRWeight: String,
        grayGWeight: String,
        grayBWeight: String,
        grayNormalize: Boolean,
        grayMode: String,
        grayInvert: Boolean,
        contrastMode: String,
        contrastPerChannel: Boolean,
        contrastInMin: String,
        contrastInMax: String,
        contrastOutMin: String,
        contrastOutMax: String,
        contrastClipLow: String,
        contrastClipHigh: String,
        contrastInvert: Boolean,
        gammaGain: String,
        gammaOffset: String,
        gammaChannel: String,
        gammaInvert: Boolean,
        grayWorldStrength: String,
        grayWorldMaxGain: String,
        grayWorldStatistic: String,
        grayWorldPreserveLuminance: Boolean
    ) -> Unit,
    onSaveResult: () -> Unit
) {
    val context = LocalContext.current

    var step by remember { mutableStateOf(VisionScreenStep.Main) }
    var assetPickerTarget by remember { mutableStateOf<AssetPickerTarget?>(null) }

    var selectedGroup by remember { mutableStateOf<DesignMethodGroup?>(null) }
    var selectedMethodTitle by remember { mutableStateOf("Результат") }
    var dynamicMethod by remember { mutableStateOf<MethodDto?>(null) }
    var dynamicValues by remember { mutableStateOf<Map<String, String>>(emptyMap()) }
    // Черновики отдельных методов живут при переходах между экранами.
    val methodDrafts = remember { mutableStateMapOf<String, Map<String, String>>() }

    var gammaValue by remember { mutableStateOf("0.70") }
    var blurRadius by remember { mutableStateOf("2.00") }
    var strength by remember { mutableStateOf("1.00") }
    var sigma by remember { mutableStateOf("80.00") }

    var grayRWeight by remember { mutableStateOf("0.299") }
    var grayGWeight by remember { mutableStateOf("0.587") }
    var grayBWeight by remember { mutableStateOf("0.114") }
    var grayNormalize by remember { mutableStateOf(true) }
    var grayMode by remember { mutableStateOf("average") }
    var grayInvert by remember { mutableStateOf(false) }

    var contrastMode by remember { mutableStateOf("auto") }
    var contrastPerChannel by remember { mutableStateOf(false) }
    var contrastInMin by remember { mutableStateOf("0") }
    var contrastInMax by remember { mutableStateOf("255") }
    var contrastOutMin by remember { mutableStateOf("0") }
    var contrastOutMax by remember { mutableStateOf("255") }
    var contrastClipLow by remember { mutableStateOf("0.00") }
    var contrastClipHigh by remember { mutableStateOf("0.00") }
    var contrastInvert by remember { mutableStateOf(false) }

    var gammaGain by remember { mutableStateOf("1.00") }
    var gammaOffset by remember { mutableStateOf("0.00") }
    var gammaChannel by remember { mutableStateOf("all") }
    var gammaInvert by remember { mutableStateOf(false) }

    var grayWorldStrength by remember { mutableStateOf("1.00") }
    var grayWorldMaxGain by remember { mutableStateOf("3.00") }
    var grayWorldStatistic by remember { mutableStateOf("mean") }
    var grayWorldPreserveLuminance by remember { mutableStateOf(true) }

    var colorPickerState by remember { mutableStateOf<Pair<Int, ColorEditTarget>?>(null) }
    var pixelPickerPairIndex by remember { mutableStateOf<Int?>(null) }

    val colorPairs = remember {
        mutableStateListOf(
            ColorPairState("#808080", "#FFA0A0")
        )
    }

    // Предпросмотр декодируется в IO и уменьшается до безопасного размера.
    val originalBitmap by produceState<Bitmap?>(null, selectedImageUri) {
        value = withContext(Dispatchers.IO) {
            try {
                selectedImageUri?.let { decodeImagePreview(context.contentResolver, it) }
            } catch (_: Exception) {
                null
            }
        }
    }

    val secondPreview by produceState<Bitmap?>(null, secondImageUri) {
        value = withContext(Dispatchers.IO) {
            try { secondImageUri?.let { decodeImagePreview(context.contentResolver, it) } }
            catch (_: Exception) { null }
        }
    }

    // Когда backend доступен, категории и методы получаем из единого реестра.
    val groups = remember(methodCatalog) {
        if (methodCatalog.isEmpty()) createDesignGroups() else createCatalogGroups(methodCatalog)
    }

    fun runCurrentMethod(
        methodKey: String,
        rsrcHex: String = "#808080",
        rdstHex: String = "#FFA0A0",
        encodedColorPairs: String = ""
    ) {
        onProcessMethod(
            methodKey,
            rsrcHex,
            rdstHex,
            encodedColorPairs,
            gammaValue,
            blurRadius,
            strength,
            sigma,
            grayRWeight,
            grayGWeight,
            grayBWeight,
            grayNormalize,
            grayMode,
            grayInvert,
            contrastMode,
            contrastPerChannel,
            contrastInMin,
            contrastInMax,
            contrastOutMin,
            contrastOutMax,
            contrastClipLow,
            contrastClipHigh,
            contrastInvert,
            gammaGain,
            gammaOffset,
            gammaChannel,
            gammaInvert,
            grayWorldStrength,
            grayWorldMaxGain,
            grayWorldStatistic,
            grayWorldPreserveLuminance
        )
    }

    LaunchedEffect(selectedImageUri) {
        if (selectedImageUri != null) {
            step = VisionScreenStep.Main
            selectedGroup = null
            selectedMethodTitle = "Результат"
            colorPickerState = null
            pixelPickerPairIndex = null
        }
    }

    LaunchedEffect(activeVersionId, history, methodCatalog) {
        history.firstOrNull { it.id == activeVersionId }?.let { version ->
            selectedMethodTitle = version.title
            dynamicMethod = methodCatalog.firstOrNull { it.methodId == version.methodId }
        }
    }

    LaunchedEffect(processedBitmap) {
        // S16: keep intermediate workflow results on the AI screen; otherwise
        // navigating to Result after step 1 hides the "next step" control.
        if (processedBitmap != null && !(step == VisionScreenStep.AiChat && workflowPlan != null && (workflowBusy || workflowLogs.isNotEmpty()))) {
            step = VisionScreenStep.Result
        }
    }

    // Один и тот же каталог assets/sprite используется для A и B, но выборы независимы.
    assetPickerTarget?.let { target ->
        AssetImagePickerDialog(
            title = when (target) {
                AssetPickerTarget.PHOTO_A -> "Выбрать фотографию A"
                AssetPickerTarget.PHOTO_B -> "Выбрать фотографию B"
                AssetPickerTarget.BATCH -> "Добавить спрайт в пакет"
            },
            onDismiss = { assetPickerTarget = null },
            onSelectImage = { fileName ->
                assetPickerTarget = null
                when (target) {
                    AssetPickerTarget.PHOTO_A -> onSelectAssetImage(fileName)
                    AssetPickerTarget.PHOTO_B -> onPickSecondAssetImage(fileName)
                    AssetPickerTarget.BATCH -> onPickBatchAsset(fileName)
                }
            }
        )
    }

    colorPickerState?.let { state ->
        val pairIndex = state.first
        val target = state.second
        val pair = colorPairs.getOrNull(pairIndex)

        if (pair != null) {
            BlenderColorPickerDialog(
                title = if (target == ColorEditTarget.Source) "Опорный цвет" else "Новый цвет",
                initialHex = if (target == ColorEditTarget.Source) pair.sourceHex else pair.targetHex,
                onDismiss = { colorPickerState = null },
                onSelect = { selectedHex ->
                    val currentPair = colorPairs[pairIndex]

                    colorPairs[pairIndex] = if (target == ColorEditTarget.Source) {
                        currentPair.copy(sourceHex = selectedHex)
                    } else {
                        currentPair.copy(targetHex = selectedHex)
                    }

                    colorPickerState = null
                }
            )
        }
    }

    // Делегированное Compose State нельзя smart-cast после проверки на null.
    // Локальная неизменяемая ссылка также фиксирует кадр для открытой пипетки.
    val bitmapForPicker = originalBitmap
    pixelPickerPairIndex?.let { pairIndex ->
        if (bitmapForPicker != null && colorPairs.getOrNull(pairIndex) != null) {
            PixelPickerDialog(
                bitmap = bitmapForPicker,
                onDismiss = { pixelPickerPairIndex = null },
                onPickColor = { selectedHex ->
                    // Индекс мог измениться, пока был открыт диалог.
                    colorPairs.getOrNull(pairIndex)?.let { pair ->
                        colorPairs[pairIndex] = pair.copy(sourceHex = selectedHex)
                    }
                    pixelPickerPairIndex = null
                }
            )
        }
    }

    fun openSavedParameters(methodId: String, savedValues: Map<String, String>) {
        val spec = methodCatalog.firstOrNull { it.methodId == methodId } ?: return
        if (selectedImageUri == null) return
        dynamicMethod = spec
        val validKeys = spec.parameters.map { it.key }.toSet()
        dynamicValues = spec.parameters.associate { it.key to it.defaultText } +
            savedValues.filterKeys { it in validKeys }
        methodDrafts[methodId] = dynamicValues
        selectedMethodTitle = spec.nameRu
        step = VisionScreenStep.DynamicSetup
    }

    Surface(
        modifier = Modifier.fillMaxSize(),
        color = ScreenBgBottom
    ) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .background(Brush.verticalGradient(listOf(ScreenBgTop, ScreenBgBottom)))
        ) {
            AnimatedContent(
                targetState = step,
                label = "pc_vision_screen_step"
            ) { currentStep ->
                when (currentStep) {
                    VisionScreenStep.Main -> {
                        MainDesignScreen(
                            selectedImageUri = selectedImageUri,
                            originalBitmap = originalBitmap,
                            groups = groups,
                            message = message,
                            isLoading = isLoading,
                            isBackendOnline = isBackendOnline,
                            backendStatusMessage = backendStatusMessage,
                            onCheckBackend = onCheckBackend,
                            onPickImage = { assetPickerTarget = AssetPickerTarget.PHOTO_A },
                            onPickGalleryImage = onPickGalleryImage,
                            onOpenHistory = { step = VisionScreenStep.History },
                            onOpenProjects = { step = VisionScreenStep.ServerProjects },
                            onOpenBatch = { step = VisionScreenStep.Batch },
                            onOpenAi = {
                                onAiRefresh()
                                step = VisionScreenStep.AiChat
                            },
                            onOpenGroup = { group ->
                                selectedGroup = group
                                step = VisionScreenStep.Methods
                            }
                        )
                    }

                    VisionScreenStep.ServerProjects -> {
                        ServerProjectsScreen(selectedImageUri, methodCatalog,
                            onBack = { step = VisionScreenStep.Main })
                    }

                    VisionScreenStep.Methods -> {
                        MethodsDesignScreen(
                            group = selectedGroup,
                            selectedImageUri = selectedImageUri,
                            isLoading = isLoading,
                            message = message,
                            onBack = { step = VisionScreenStep.Main },
                            onRunMethod = { method ->
                                if (selectedImageUri == null) {
                                    step = VisionScreenStep.Main
                                } else {
                                    selectedMethodTitle = method.title

                                    step = when (method.key) {
                                        "grayscale_weighted" -> VisionScreenStep.GrayscaleWeightedSetup
                                        "grayscale_average" -> VisionScreenStep.GrayscaleAverageSetup
                                        "linear_contrast" -> VisionScreenStep.LinearContrastSetup
                                        "gamma_correction" -> VisionScreenStep.GammaCorrectionSetup
                                        "blur" -> VisionScreenStep.BlurSetup
                                        "gray_world" -> VisionScreenStep.GrayWorldSetup
                                        "color_correction" -> VisionScreenStep.ColorCorrectionSetup
                                        else -> {
                                            val spec = methodCatalog.firstOrNull { it.methodId == method.key }
                                            if (spec != null) {
                                                dynamicMethod = spec
                                                dynamicValues = spec.parameters.associate { it.key to it.defaultText } +
                                                    (methodDrafts[spec.methodId] ?: emptyMap())
                                                VisionScreenStep.DynamicSetup
                                            } else {
                                                // Режим без каталога: доступны исходные методы.
                                                runCurrentMethod(method.key)
                                                step
                                            }
                                        }
                                    }
                                }
                            }
                        )
                    }

                    VisionScreenStep.GrayscaleWeightedSetup -> {
                        GrayscaleWeightedSetupScreen(
                            rWeight = grayRWeight,
                            gWeight = grayGWeight,
                            bWeight = grayBWeight,
                            normalize = grayNormalize,
                            invert = grayInvert,
                            isLoading = isLoading,
                            message = message,
                            onRWeightChange = { grayRWeight = it },
                            onGWeightChange = { grayGWeight = it },
                            onBWeightChange = { grayBWeight = it },
                            onNormalizeChange = { grayNormalize = it },
                            onInvertChange = { grayInvert = it },
                            onBack = { step = VisionScreenStep.Methods },
                            onApply = { runCurrentMethod("grayscale_weighted") }
                        )
                    }

                    VisionScreenStep.GrayscaleAverageSetup -> {
                        GrayscaleAverageSetupScreen(
                            mode = grayMode,
                            invert = grayInvert,
                            isLoading = isLoading,
                            message = message,
                            onModeChange = { grayMode = it },
                            onInvertChange = { grayInvert = it },
                            onBack = { step = VisionScreenStep.Methods },
                            onApply = { runCurrentMethod("grayscale_average") }
                        )
                    }

                    VisionScreenStep.LinearContrastSetup -> {
                        LinearContrastSetupScreen(
                            contrastMode = contrastMode,
                            perChannel = contrastPerChannel,
                            inMin = contrastInMin,
                            inMax = contrastInMax,
                            outMin = contrastOutMin,
                            outMax = contrastOutMax,
                            clipLow = contrastClipLow,
                            clipHigh = contrastClipHigh,
                            invert = contrastInvert,
                            isLoading = isLoading,
                            message = message,
                            onContrastModeChange = { contrastMode = it },
                            onPerChannelChange = { contrastPerChannel = it },
                            onInMinChange = { contrastInMin = it },
                            onInMaxChange = { contrastInMax = it },
                            onOutMinChange = { contrastOutMin = it },
                            onOutMaxChange = { contrastOutMax = it },
                            onClipLowChange = { contrastClipLow = it },
                            onClipHighChange = { contrastClipHigh = it },
                            onInvertChange = { contrastInvert = it },
                            onBack = { step = VisionScreenStep.Methods },
                            onApply = { runCurrentMethod("linear_contrast") }
                        )
                    }

                    VisionScreenStep.GammaCorrectionSetup -> {
                        GammaCorrectionSetupScreen(
                            gamma = gammaValue,
                            gain = gammaGain,
                            offset = gammaOffset,
                            channel = gammaChannel,
                            invert = gammaInvert,
                            isLoading = isLoading,
                            message = message,
                            onGammaChange = { gammaValue = it },
                            onGainChange = { gammaGain = it },
                            onOffsetChange = { gammaOffset = it },
                            onChannelChange = { gammaChannel = it },
                            onInvertChange = { gammaInvert = it },
                            onBack = { step = VisionScreenStep.Methods },
                            onApply = { runCurrentMethod("gamma_correction") }
                        )
                    }

                    VisionScreenStep.BlurSetup -> {
                        BlurSetupScreen(
                            radius = blurRadius,
                            isLoading = isLoading,
                            message = message,
                            onRadiusChange = { blurRadius = it },
                            onBack = { step = VisionScreenStep.Methods },
                            onApply = { runCurrentMethod("blur") }
                        )
                    }

                    VisionScreenStep.GrayWorldSetup -> {
                        GrayWorldSetupScreen(
                            strength = grayWorldStrength,
                            maxGain = grayWorldMaxGain,
                            statistic = grayWorldStatistic,
                            preserveLuminance = grayWorldPreserveLuminance,
                            isLoading = isLoading,
                            message = message,
                            onStrengthChange = { grayWorldStrength = it },
                            onMaxGainChange = { grayWorldMaxGain = it },
                            onStatisticChange = { grayWorldStatistic = it },
                            onPreserveLuminanceChange = { grayWorldPreserveLuminance = it },
                            onBack = { step = VisionScreenStep.Methods },
                            onApply = { runCurrentMethod("gray_world") }
                        )
                    }

                    VisionScreenStep.ColorCorrectionSetup -> {
                        ColorCorrectionSetupScreen(
                            colorPairs = colorPairs,
                            strength = strength,
                            sigma = sigma,
                            isLoading = isLoading,
                            message = message,
                            canPickPixel = originalBitmap != null,
                            onStrengthChange = { strength = it },
                            onSigmaChange = { sigma = it },
                            onAddPair = { colorPairs.add(ColorPairState("#808080", "#FFA0A0")) },
                            onRemovePair = { index ->
                                if (colorPairs.size > 1) colorPairs.removeAt(index)
                            },
                            onSourceHexChange = { index, hex ->
                                val currentPair = colorPairs[index]
                                colorPairs[index] = currentPair.copy(sourceHex = hex)
                            },
                            onTargetHexChange = { index, hex ->
                                val currentPair = colorPairs[index]
                                colorPairs[index] = currentPair.copy(targetHex = hex)
                            },
                            onOpenColorPicker = { index, target -> colorPickerState = index to target },
                            onPickSourceFromImage = { index -> pixelPickerPairIndex = index },
                            onBack = { step = VisionScreenStep.Methods },
                            onApply = {
                                val encodedPairs = colorPairs.joinToString(";") { pair ->
                                    "${pair.sourceHex}>${pair.targetHex}"
                                }
                                val firstPair = colorPairs.firstOrNull()
                                runCurrentMethod(
                                    methodKey = "color_correction",
                                    rsrcHex = firstPair?.sourceHex ?: "#808080",
                                    rdstHex = firstPair?.targetHex ?: "#FFA0A0",
                                    encodedColorPairs = encodedPairs
                                )
                            }
                        )
                    }

                    VisionScreenStep.DynamicSetup -> {
                        dynamicMethod?.let { spec ->
                            DynamicMethodSettingsScreen(
                                method = spec,
                                values = dynamicValues,
                                loading = isLoading,
                                message = message,
                                onChange = { key, value ->
                                    dynamicValues = dynamicValues + (key to value)
                                    methodDrafts[spec.methodId] = dynamicValues
                                },
                                onBack = { step = VisionScreenStep.Methods },
                                onApply = { onProcessDynamicMethod(spec.methodId, dynamicValues) },
                                originalBitmap = originalBitmap,
                                secondImageUri = secondImageUri,
                                secondImageSource = secondImageSource,
                                secondBitmap = secondPreview,
                                onPickSecondGalleryImage = onPickSecondGalleryImage,
                                onPickSecondAssetImage = { assetPickerTarget = AssetPickerTarget.PHOTO_B },
                                onClearSecondGalleryImage = onClearSecondGalleryImage
                            )
                        }
                    }

                    VisionScreenStep.AiChat -> {
                        S14AiChatScreen(
                            neuralStatus = neuralStatus,
                            neuralBusy = neuralBusy,
                            neuralNotice = neuralNotice,
                            onNeuralRefresh = onNeuralRefresh,
                            onNeuralRun = onNeuralRun,
                            onNeuralCancel = onNeuralCancel,
                            photo = originalBitmap,
                            photoB = secondPreview,
                            hasImage = selectedImageUri != null,
                            hasSecondImage = secondImageUri != null,
                            onPickBGallery = onPickSecondGalleryImage,
                            onPickBAsset = { assetPickerTarget = AssetPickerTarget.PHOTO_B },
                            onClearB = onClearSecondGalleryImage,
                            turns = aiTurns,
                            busy = aiBusy,
                            status = aiStatus,
                            notice = aiNotice,
                            onSend = onAiSend,
                            onClear = onAiClear,
                            onCancel = onAiCancel,
                            onRefresh = onAiRefresh,
                            agentPlan = agentPlan,
                            agentBusy = agentBusy,
                            agentNotice = agentNotice,
                            onAgentPropose = onAgentPropose,
                            onAgentExecute = onAgentExecute,
                            onAgentCancel = onAgentCancel,
                            workflowPlan = workflowPlan,
                            workflowBusy = workflowBusy,
                            workflowNotice = workflowNotice,
                            workflowLogs = workflowLogs,
                            workflowPrevious = workflowPrevious,
                            workflowPreview = workflowPreview,
                            onWorkflowPropose = onWorkflowPropose,
                            onWorkflowNext = onWorkflowNext,
                            onWorkflowCancel = onWorkflowCancel,
                            onWorkflowOpenResult = { step = VisionScreenStep.Result },
                            onBack = { step = VisionScreenStep.Main }
                        )
                    }

                    VisionScreenStep.Batch -> {
                        S11BatchScreen(
                            methods = methodCatalog,
                            presets = savedPresets,
                            batch = batchItems,
                            running = batchRunning,
                            importing = batchImporting,
                            exporting = batchExporting,
                            message = batchMessage,
                            server = serverBatchState,
                            serverBusy = serverBatchBusy,
                            serverMessage = serverBatchMessage,
                            onServerSubmit = onServerBatchSubmit,
                            onServerRefresh = onServerBatchRefresh,
                            onServerCancel = onServerBatchCancel,
                            onServerRetry = onServerBatchRetry,
                            onServerExport = onServerBatchExport,
                            onBack = { step = VisionScreenStep.Main },
                            onGallery = onPickBatchGallery,
                            onAsset = { assetPickerTarget = AssetPickerTarget.BATCH },
                            onStart = onBatchStart,
                            onRetry = onBatchRetry,
                            onCancel = onBatchCancel,
                            onRemove = onBatchRemove,
                            onClear = onBatchClear,
                            onExport = onBatchExportZip,
                            onOpenResult = { id -> onHistoryOpen(id) }
                        )
                    }

                    VisionScreenStep.History -> {
                        S11HistoryScreen(
                            versions = history,
                            presets = savedPresets,
                            activeId = activeVersionId,
                            activeSessionId = activeSessionId,
                            message = historyMessage,
                            hasSelectedImage = selectedImageUri != null,
                            onBack = { step = VisionScreenStep.Main },
                            onOpen = onHistoryOpen,
                            onOriginal = { sessionId ->
                                onHistoryOriginal(sessionId)
                                step = VisionScreenStep.Main
                            },
                            onUndo = {
                                onHistoryUndo()
                                if (activeVersionId != null &&
                                    history.firstOrNull { it.id == activeVersionId }?.parentId == null)
                                    step = VisionScreenStep.Main
                            },
                            onRedo = onHistoryRedo,
                            onFavorite = onHistoryFavorite,
                            onDeleteVersion = onHistoryDeleteVersion,
                            onMakePreset = onHistorySavePreset,
                            onApplyPreset = ::openSavedParameters,
                            onDeletePreset = onHistoryDeletePreset
                        )
                    }

                    VisionScreenStep.Result -> {
                        ResultDesignScreen(
                            title = selectedMethodTitle,
                            originalBitmap = originalBitmap,
                            processedBitmap = processedBitmap,
                            componentMetrics = componentMetrics,
                            imageAnalysis = imageAnalysis,
                            comparison = comparison,
                            onOpenHistory = { step = VisionScreenStep.History },
                            onHistoryUndo = {
                                val returningToOriginal = history.firstOrNull { it.id == activeVersionId }
                                    ?.parentId == null
                                onHistoryUndo()
                                if (returningToOriginal) step = VisionScreenStep.Main
                            },
                            onHistoryRedo = onHistoryRedo,
                            canUndo = activeVersionId != null,
                            canRedo = history.any { it.sessionId == activeSessionId && it.parentId == activeVersionId },
                            featureMetrics = featureMetrics,
                            documentResult = documentResult,
                            ocrResult = ocrResult,
                            pipelineSteps = pipelineSteps,
                            onDocumentCornersUse = if (dynamicMethod?.methodId == "document_borders" &&
                                documentResult?.cornersPercent?.size == 4) {
                                { corners ->
                                    val scan = methodCatalog.firstOrNull { it.methodId == "document_scan" }
                                    if (scan != null) {
                                        val names = listOf("tl_x", "tl_y", "tr_x", "tr_y", "br_x", "br_y", "bl_x", "bl_y")
                                        val coords = corners.flatMap { listOf(it.x, it.y) }
                                        val defaults = scan.parameters.associate { it.key to it.defaultText }
                                        dynamicMethod = scan
                                        dynamicValues = defaults + names.zip(coords.map { "%.2f".format(java.util.Locale.US, it) }).toMap() +
                                            ("corner_mode" to "manual")
                                        methodDrafts[scan.methodId] = dynamicValues
                                        selectedMethodTitle = scan.nameRu
                                        step = VisionScreenStep.DynamicSetup
                                    }
                                }
                            } else null,
                            isLoading = isLoading,
                            isSavingResult = isSavingResult,
                            saveResultMessage = saveResultMessage,
                            message = message,
                            onBack = { step = VisionScreenStep.Main },
                            onChangeMethod = { step = VisionScreenStep.Main },
                            onSave = { onSaveResult() },
                            onSpectrumFrequencySelect = if (dynamicMethod?.methodId == "fft_spectrum") {
                                { frequencyX, frequencyY ->
                                    val notch = methodCatalog.firstOrNull { it.methodId == "fft_notch_reject" }
                                    if (notch != null) {
                                        val defaults = notch.parameters.associate { it.key to it.defaultText }
                                        dynamicMethod = notch
                                        dynamicValues = defaults + mapOf(
                                            "frequency_x" to frequencyX.toString(),
                                            "frequency_y" to frequencyY.toString())
                                        methodDrafts[notch.methodId] = dynamicValues
                                        selectedMethodTitle = notch.nameRu
                                        step = VisionScreenStep.DynamicSetup
                                    }
                                }
                            } else null
                        )
                    }
                }
            }
        }
    }
}


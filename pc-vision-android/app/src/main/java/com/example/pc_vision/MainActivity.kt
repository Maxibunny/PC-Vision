package com.example.pc_vision

import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import com.example.pc_vision.ui.MainViewModel
import com.example.pc_vision.ui.screens.PcVisionScreen

class MainActivity : ComponentActivity() {

    private val viewModel: MainViewModel by viewModels()

    private val galleryPicker = registerForActivityResult(
        ActivityResultContracts.GetContent()
    ) { uri ->
        if (uri != null) viewModel.setSelectedGalleryImage(uri)
    }

    private val batchGalleryPicker = registerForActivityResult(
        ActivityResultContracts.GetMultipleContents()
    ) { uris ->
        if (uris.isNotEmpty()) viewModel.addBatchGalleryImages(uris)
    }

    private val batchZipPicker = registerForActivityResult(
        ActivityResultContracts.CreateDocument("application/zip")
    ) { uri -> if (uri != null) viewModel.exportBatchZip(uri) }

    private val serverBatchZipPicker = registerForActivityResult(
        ActivityResultContracts.CreateDocument("application/zip")
    ) { uri -> if (uri != null) viewModel.exportServerBatchZip(uri) }

    private val secondGalleryPicker = registerForActivityResult(
        ActivityResultContracts.GetContent()
    ) { uri ->
        if (uri != null) viewModel.setSecondGalleryImage(uri)
    }

    private val storagePermission = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) viewModel.saveProcessedImageToGallery(this)
        else viewModel.notifySavePermissionDenied()
    }

    private fun saveWithPermission() {
        if (Build.VERSION.SDK_INT <= 28 && ContextCompat.checkSelfPermission(
                this, Manifest.permission.WRITE_EXTERNAL_STORAGE
            ) != PackageManager.PERMISSION_GRANTED
        ) {
            storagePermission.launch(Manifest.permission.WRITE_EXTERNAL_STORAGE)
        } else {
            viewModel.saveProcessedImageToGallery(this)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()

        setContent {
            val neuralStatus by viewModel.neuralStatus.collectAsState()
            val neuralBusy by viewModel.neuralBusy.collectAsState()
            val neuralNotice by viewModel.neuralNotice.collectAsState()
            val aiTurns by viewModel.aiTurns.collectAsState()
            val aiBusy by viewModel.aiBusy.collectAsState()
            val aiStatus by viewModel.aiStatus.collectAsState()
            val aiNotice by viewModel.aiNotice.collectAsState()
            val agentPlan by viewModel.agentPlan.collectAsState()
            val workflowPlan by viewModel.workflowPlan.collectAsState()
            val workflowBusy by viewModel.workflowBusy.collectAsState()
            val workflowNotice by viewModel.workflowNotice.collectAsState()
            val workflowLogs by viewModel.workflowLogs.collectAsState()
            val workflowPrevious by viewModel.workflowPrevious.collectAsState()
            val workflowPreview by viewModel.workflowPreview.collectAsState()
            val agentBusy by viewModel.agentBusy.collectAsState()
            val agentNotice by viewModel.agentNotice.collectAsState()
            val selectedImageUri by viewModel.selectedImageUri.collectAsState()
            val secondImageUri by viewModel.secondImageUri.collectAsState()
            val secondImageSource by viewModel.secondImageSource.collectAsState()
            val processedBitmap by viewModel.processedBitmap.collectAsState()
            val componentMetrics by viewModel.componentMetrics.collectAsState()
            val imageAnalysis by viewModel.imageAnalysis.collectAsState()
            val comparison by viewModel.comparison.collectAsState()
            val history by viewModel.history.collectAsState()
            val savedPresets by viewModel.savedPresets.collectAsState()
            val activeVersionId by viewModel.activeVersionId.collectAsState()
            val activeSessionId by viewModel.activeSessionId.collectAsState()
            val historyMessage by viewModel.historyMessage.collectAsState()
            val batchItems by viewModel.batchItems.collectAsState()
            val batchRunning by viewModel.isBatchRunning.collectAsState()
            val batchImporting by viewModel.isBatchImporting.collectAsState()
            val batchExporting by viewModel.isBatchExporting.collectAsState()
            val batchMessage by viewModel.batchMessage.collectAsState()
            val serverBatchState by viewModel.serverBatchState.collectAsState()
            val serverBatchBusy by viewModel.serverBatchBusy.collectAsState()
            val serverBatchMessage by viewModel.serverBatchMessage.collectAsState()
            val featureMetrics by viewModel.featureMetrics.collectAsState()
            val documentResult by viewModel.documentResult.collectAsState()
            val ocrResult by viewModel.ocrResult.collectAsState()
            val pipelineSteps by viewModel.pipelineSteps.collectAsState()
            val methods by viewModel.catalogMethods.collectAsState()
            val isLoading by viewModel.isLoading.collectAsState()
            val message by viewModel.message.collectAsState()
            val isSavingResult by viewModel.isSavingResult.collectAsState()
            val saveResultMessage by viewModel.saveResultMessage.collectAsState()
            val isBackendOnline by viewModel.isBackendOnline.collectAsState()
            val backendStatusMessage by viewModel.backendStatusMessage.collectAsState()


            PcVisionScreen(
                neuralStatus = neuralStatus,
                neuralBusy = neuralBusy,
                neuralNotice = neuralNotice,
                onNeuralRefresh = viewModel::checkNeuralModels,
                onNeuralRun = viewModel::runNeuralModel,
                onNeuralCancel = viewModel::cancelNeuralModel,
                aiTurns = aiTurns,
                aiBusy = aiBusy,
                aiStatus = aiStatus,
                aiNotice = aiNotice,
                onAiRefresh = viewModel::checkAiStatus,
                onAiSend = viewModel::sendAiPrompt,
                onAiClear = viewModel::clearAiChat,
                onAiCancel = viewModel::cancelAiRequest,
                agentPlan = agentPlan,
                agentBusy = agentBusy,
                agentNotice = agentNotice,
                onAgentPropose = viewModel::proposeAiAction,
                onAgentExecute = viewModel::applyAiAction,
                onAgentCancel = viewModel::cancelAiAction,
                workflowPlan = workflowPlan,
                workflowBusy = workflowBusy,
                workflowNotice = workflowNotice,
                workflowLogs = workflowLogs,
                workflowPrevious = workflowPrevious,
                workflowPreview = workflowPreview,
                onWorkflowPropose = viewModel::proposeAiWorkflow,
                onWorkflowNext = viewModel::runAiWorkflowStep,
                onWorkflowCancel = viewModel::cancelAiWorkflow,
                selectedImageUri = selectedImageUri,
                secondImageUri = secondImageUri,
                secondImageSource = secondImageSource,
                onPickSecondAssetImage = viewModel::setSecondAssetImage,
                onPickSecondGalleryImage = { secondGalleryPicker.launch("image/*") },
                onClearSecondGalleryImage = viewModel::clearSecondGalleryImage,
                processedBitmap = processedBitmap,
                componentMetrics = componentMetrics,
                imageAnalysis = imageAnalysis,
                comparison = comparison,
                history = history,
                savedPresets = savedPresets,
                activeVersionId = activeVersionId,
                activeSessionId = activeSessionId,
                historyMessage = historyMessage,
                batchItems = batchItems,
                batchRunning = batchRunning,
                batchImporting = batchImporting,
                batchExporting = batchExporting,
                batchMessage = batchMessage,
                serverBatchState = serverBatchState,
                serverBatchBusy = serverBatchBusy,
                serverBatchMessage = serverBatchMessage,
                onServerBatchSubmit = viewModel::submitServerBatch,
                onServerBatchRefresh = viewModel::refreshServerBatch,
                onServerBatchCancel = viewModel::cancelServerBatch,
                onServerBatchRetry = viewModel::retryServerBatch,
                onServerBatchExport = { serverBatchZipPicker.launch("PC_Vision_Server_Batch.zip") },
                onPickBatchGallery = { batchGalleryPicker.launch("image/*") },
                onPickBatchAsset = viewModel::addBatchAssetImage,
                onBatchStart = viewModel::startBatch,
                onBatchRetry = viewModel::retryBatch,
                onBatchCancel = viewModel::cancelBatch,
                onBatchRemove = viewModel::removeBatchImage,
                onBatchClear = viewModel::clearBatch,
                onBatchExportZip = { batchZipPicker.launch("PC_Vision_Batch.zip") },
                onHistoryOpen = viewModel::openHistoryVersion,
                onHistoryOriginal = viewModel::openHistoryOriginal,
                onHistoryUndo = viewModel::historyUndo,
                onHistoryRedo = viewModel::historyRedo,
                onHistoryFavorite = viewModel::toggleHistoryFavorite,
                onHistoryDeleteVersion = viewModel::deleteHistoryVersion,
                onHistorySavePreset = viewModel::saveHistoryPreset,
                onHistoryDeletePreset = viewModel::deleteHistoryPreset,
                featureMetrics = featureMetrics,
                documentResult = documentResult,
                ocrResult = ocrResult,
                pipelineSteps = pipelineSteps,
                methodCatalog = methods,
                onProcessDynamicMethod = viewModel::processDynamicMethod,
                isLoading = isLoading,
                message = message,
                isSavingResult = isSavingResult,
                saveResultMessage = saveResultMessage,
                isBackendOnline = isBackendOnline,
                backendStatusMessage = backendStatusMessage,
                onCheckBackend = {
                    viewModel.checkBackendHealth()
                },
                onPickGalleryImage = { galleryPicker.launch("image/*") },
                onSelectAssetImage = { fileName ->
                    viewModel.setSelectedAssetImage(fileName)
                },
                onProcessMethod = {
                        method,
                        rsrcHex,
                        rdstHex,
                        colorPairs,
                        gamma,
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
                        grayWorldPreserveLuminance ->
                    viewModel.processImage(
                        method = method,
                        rsrcHex = rsrcHex,
                        rdstHex = rdstHex,
                        colorPairs = colorPairs,
                        gamma = gamma,
                        blurRadius = blurRadius,
                        strength = strength,
                        sigma = sigma,
                        grayRWeight = grayRWeight,
                        grayGWeight = grayGWeight,
                        grayBWeight = grayBWeight,
                        grayNormalize = grayNormalize,
                        grayMode = grayMode,
                        grayInvert = grayInvert,
                        contrastMode = contrastMode,
                        contrastPerChannel = contrastPerChannel,
                        contrastInMin = contrastInMin,
                        contrastInMax = contrastInMax,
                        contrastOutMin = contrastOutMin,
                        contrastOutMax = contrastOutMax,
                        contrastClipLow = contrastClipLow,
                        contrastClipHigh = contrastClipHigh,
                        contrastInvert = contrastInvert,
                        gammaGain = gammaGain,
                        gammaOffset = gammaOffset,
                        gammaChannel = gammaChannel,
                        gammaInvert = gammaInvert,
                        grayWorldStrength = grayWorldStrength,
                        grayWorldMaxGain = grayWorldMaxGain,
                        grayWorldStatistic = grayWorldStatistic,
                        grayWorldPreserveLuminance = grayWorldPreserveLuminance
                    )
                },
                onSaveResult = {
                    saveWithPermission()
                }
            )
        }
    }

}

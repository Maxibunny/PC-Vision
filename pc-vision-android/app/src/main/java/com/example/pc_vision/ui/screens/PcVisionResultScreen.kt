package com.example.pc_vision.ui.screens

import android.graphics.Bitmap
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.Image
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import kotlin.math.abs
import com.example.pc_vision.network.ComponentMetrics
import com.example.pc_vision.network.ImageAnalysis
import com.example.pc_vision.network.ComparisonMetrics
import com.example.pc_vision.network.FeatureMetrics
import com.example.pc_vision.network.DocumentResult
import com.example.pc_vision.network.DocumentCorner
import com.example.pc_vision.network.OcrResult
import com.example.pc_vision.network.PipelineStep

/** Просмотр оригинала/результата, жесты и экспорт. */
@Composable
internal fun ResultDesignScreen(
    title: String,
    originalBitmap: Bitmap?,
    processedBitmap: Bitmap?,
    componentMetrics: ComponentMetrics? = null,
    imageAnalysis: ImageAnalysis? = null,
    comparison: ComparisonMetrics? = null,
    onOpenHistory: () -> Unit = {},
    onHistoryUndo: () -> Unit = {},
    onHistoryRedo: () -> Unit = {},
    canUndo: Boolean = false,
    canRedo: Boolean = false,
    featureMetrics: FeatureMetrics? = null,
    documentResult: DocumentResult? = null,
    ocrResult: OcrResult? = null,
    pipelineSteps: List<PipelineStep>? = null,
    onDocumentCornersUse: ((List<DocumentCorner>) -> Unit)? = null,
    isLoading: Boolean,
    isSavingResult: Boolean,
    saveResultMessage: String?,
    message: String,
    onBack: () -> Unit,
    onChangeMethod: () -> Unit,
    onSave: () -> Unit,
    onSpectrumFrequencySelect: ((Float, Float) -> Unit)? = null
) {
    var viewMode by remember { mutableStateOf(ResultViewMode.Processed) }
    var compareFraction by remember { mutableFloatStateOf(0.5f) }
    var choosingSpectrum by remember(processedBitmap) { mutableStateOf(false) }
    if (choosingSpectrum && processedBitmap != null && onSpectrumFrequencySelect != null) {
        SegmentationGeometryPickerDialog(
            bitmap = processedBitmap,
            rectangle = false,
            title = "Частотный пик FFT",
            instructions = "Выберите яркий пик ВНЕ центра спектра. Нулевая частота — центр. " +
                "Затем проверьте параметры симметричного подавления частотной пары.",
            pointError = { point ->
                if (spectrumPeakToNotch(point) == null)
                    "Нужен пик в диапазоне ±90% частоты Найквиста, не ближе 5% к центру."
                else null
            },
            onDismiss = { choosingSpectrum = false },
            onPick = { point, _ ->
                spectrumPeakToNotch(point)?.let { (fx, fy) ->
                    choosingSpectrum = false
                    onSpectrumFrequencySelect(fx, fy)
                }
            }
        )
    }
    // Previews may be downsampled. Compare by aspect ratio, not pixel count.
    // Different crops/geometries must not be visually misregistered.
    val canCompare = originalBitmap != null && processedBitmap != null &&
        abs(originalBitmap.width.toDouble() / originalBitmap.height -
            processedBitmap.width.toDouble() / processedBitmap.height) < 0.005
    LaunchedEffect(canCompare) {
        if (!canCompare && viewMode == ResultViewMode.Compare) {
            viewMode = ResultViewMode.Processed
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .statusBarsPadding()
            .navigationBarsPadding()
            .padding(horizontal = 22.dp)
            .padding(top = 18.dp, bottom = 22.dp),
        verticalArrangement = Arrangement.spacedBy(18.dp)
    ) {
        ScreenTopBar(title = title, onBack = onBack)

        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            ToggleButton("Результат", viewMode == ResultViewMode.Processed, { viewMode = ResultViewMode.Processed }, Modifier.weight(1f))
            ToggleButton("Оригинал", viewMode == ResultViewMode.Original, { viewMode = ResultViewMode.Original }, Modifier.weight(1f))
            if (canCompare) {
                ToggleButton("Сравнить", viewMode == ResultViewMode.Compare,
                    { viewMode = ResultViewMode.Compare }, Modifier.weight(1f))
            }
        }

        Box(
            modifier = Modifier
                .fillMaxWidth()
                .weight(1f)
                .pointerInput(Unit) {
                    var totalDrag = 0f
                    detectHorizontalDragGestures(
                        onDragStart = { totalDrag = 0f },
                        onHorizontalDrag = { change, dragAmount ->
                            totalDrag += dragAmount
                            when {
                                totalDrag >= 70f -> {
                                    viewMode = ResultViewMode.Original
                                    totalDrag = 0f
                                    change.consume()
                                }
                                totalDrag <= -70f -> {
                                    viewMode = ResultViewMode.Processed
                                    totalDrag = 0f
                                    change.consume()
                                }
                            }
                        }
                    )
                },
            contentAlignment = Alignment.Center
        ) {
            when {
                isLoading -> ResultPlaceholder(text = "Обработка изображения...", isLoading = true)
                viewMode == ResultViewMode.Compare && canCompare -> {
                    Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        Image(
                            bitmap = originalBitmap!!.asImageBitmap(),
                            contentDescription = "Оригинал для сравнения",
                            modifier = Modifier.fillMaxSize().clip(RoundedCornerShape(28.dp)),
                            contentScale = ContentScale.Fit
                        )
                        Image(
                            bitmap = processedBitmap!!.asImageBitmap(),
                            contentDescription = "Обработанная часть сравнения",
                            modifier = Modifier.fillMaxSize().clip(RoundedCornerShape(28.dp))
                                .drawWithContent {
                                    // clipRect uses a nested DrawScope. Preserve the
                                    // ContentDrawScope receiver for its drawContent().
                                    val contentScope = this
                                    clipRect(right = size.width * compareFraction) {
                                        contentScope.drawContent()
                                    }
                                },
                            contentScale = ContentScale.Fit
                        )
                    }
                }
                viewMode == ResultViewMode.Processed && processedBitmap != null -> {
                    Image(
                        bitmap = processedBitmap.asImageBitmap(),
                        contentDescription = "Processed image",
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(28.dp)),
                        contentScale = ContentScale.Fit
                    )
                }
                viewMode == ResultViewMode.Original && originalBitmap != null -> {
                    Image(
                        bitmap = originalBitmap.asImageBitmap(),
                        contentDescription = "Original image",
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(28.dp)),
                        contentScale = ContentScale.Fit
                    )
                }
                else -> ResultPlaceholder(text = "Нет изображения", isLoading = false)
            }
        }

        if (viewMode == ResultViewMode.Compare && canCompare) {
            Text("Слева — результат, справа — оригинал",
                style = MaterialTheme.typography.labelSmall, color = TextSecondary)
            Slider(
                value = compareFraction,
                onValueChange = { compareFraction = it },
                valueRange = 0f..1f,
                modifier = Modifier.fillMaxWidth()
            )
        }
        Text(
            text = when (viewMode) {
                ResultViewMode.Processed -> "Смахните вправо, чтобы увидеть оригинал"
                ResultViewMode.Original -> "Смахните влево, чтобы вернуться к результату"
                ResultViewMode.Compare -> "Перемещайте ползунок для сравнения до/после"
            },
            color = TextSecondary,
            style = MaterialTheme.typography.bodySmall,
            modifier = Modifier.fillMaxWidth(),
            textAlign = TextAlign.Center
        )

        if (onSpectrumFrequencySelect != null && processedBitmap != null) {
            FilledTonalButton(
                onClick = { choosingSpectrum = true },
                modifier = Modifier.fillMaxWidth()
            ) { Text("Выбрать частоту на спектре") }
            Text("Нажатие на пик перенесёт координаты в фильтр FFT. " +
                 "Подавляется симметричная пара ±f, а не только выбранная точка.",
                 style = MaterialTheme.typography.bodySmall)
        }

        // Statistics and OCR can be long; keep the image and action bar reachable
        // on small screens rather than letting cards consume all vertical space.
        if (documentResult != null || ocrResult != null || featureMetrics != null ||
            componentMetrics != null || imageAnalysis != null || comparison != null || pipelineSteps != null) {
            Column(
                modifier = Modifier.fillMaxWidth().heightIn(max = 230.dp)
                    .verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
            pipelineSteps?.let { steps -> PipelineStepsPanel(steps) }
            documentResult?.let { doc ->
                DocumentResultPanel(doc, onDocumentCornersUse)
            }
            ocrResult?.let { ocr ->
                OcrResultPanel(ocr)
            }
            featureMetrics?.let { FeatureMetricsPanel(it) }
    
            componentMetrics?.let { stats ->
                Text(
                    text = "Найдено объектов: ${stats.count} · показано: ${stats.shownCount}\n" +
                        "Суммарная площадь: ${stats.totalAreaPx} px² · крупнейший: ${stats.largestAreaPx} px²\n" +
                        "Измерения по пикселям; без калибровки это не см².",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.fillMaxWidth()
                )
            }
    
            imageAnalysis?.let { ImageAnalyticsPanel(it) }
            comparison?.let { ComparisonMetricsPanel(it) }
            }
        }

        AnimatedVisibility(visible = !saveResultMessage.isNullOrBlank() || message.isNotBlank() || isSavingResult) {
            StatusCard(
                text = when {
                    isSavingResult -> "Сохранение результата..."
                    !saveResultMessage.isNullOrBlank() -> saveResultMessage
                    else -> message
                },
                isLoading = isSavingResult,
                isError = message.startsWith("Ошибка")
            )
        }

        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            FilledTonalButton(onClick = onHistoryUndo, enabled = canUndo, modifier = Modifier.weight(1f)) {
                Text("↶ Шаг назад")
            }
            FilledTonalButton(onClick = onHistoryRedo, enabled = canRedo, modifier = Modifier.weight(1f)) {
                Text("↷ Шаг вперёд")
            }
            FilledTonalButton(onClick = onOpenHistory, modifier = Modifier.weight(1f)) {
                Text("История")
            }
        }

        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            FilledTonalButton(
                onClick = onChangeMethod,
                modifier = Modifier
                    .weight(1f)
                    .height(56.dp),
                shape = RoundedCornerShape(20.dp),
                colors = ButtonDefaults.filledTonalButtonColors(containerColor = CardWhite, contentColor = TextPrimary)
            ) {
                Text(text = "↻ Изменить метод", fontWeight = FontWeight.Bold)
            }

            Button(
                onClick = onSave,
                enabled = processedBitmap != null && !isSavingResult,
                modifier = Modifier
                    .weight(1f)
                    .height(56.dp),
                shape = RoundedCornerShape(20.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = Accent,
                    contentColor = Color.White,
                    disabledContainerColor = SoftBorder,
                    disabledContentColor = TextSecondary
                )
            ) {
                Text(text = "↓ Скачать", fontWeight = FontWeight.Bold)
            }
        }
    }
}


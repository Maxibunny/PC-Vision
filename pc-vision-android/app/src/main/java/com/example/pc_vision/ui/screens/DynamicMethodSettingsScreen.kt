package com.example.pc_vision.ui.screens

import android.graphics.Bitmap
import android.net.Uri

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedButton
import java.util.Locale
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.example.pc_vision.network.dto.MethodDto

/** Отдельный экран метода. Поля, ограничения и пресеты приходят с Django. */
@Composable
fun DynamicMethodSettingsScreen(
    method: MethodDto,
    values: Map<String, String>,
    loading: Boolean,
    message: String,
    onChange: (String, String) -> Unit,
    onBack: () -> Unit,
    onApply: () -> Unit,
    originalBitmap: Bitmap? = null,
    secondImageUri: Uri? = null,
    secondImageSource: String? = null,
    secondBitmap: Bitmap? = null,
    onPickSecondGalleryImage: () -> Unit = {},
    onPickSecondAssetImage: () -> Unit = {},
    onClearSecondGalleryImage: () -> Unit = {}
) {
    val errors = formErrors(method, values)
    val requiresPair = "REFERENCE_IMAGE" in method.inputTypes
    val missingPair = requiresPair && secondImageUri == null
    var pickingNeutral by remember(method.methodId) { mutableStateOf(false) }
    var pickingGeometry by remember(method.methodId) { mutableStateOf(false) }
    var pickingDocumentCorners by remember(method.methodId) { mutableStateOf(false) }
    val documentCorners = method.methodId in setOf("document_perspective", "document_scan")
    if (pickingDocumentCorners && originalBitmap != null && documentCorners) {
        DocumentCornerPickerDialog(
            bitmap = originalBitmap,
            onDismiss = { pickingDocumentCorners = false },
            onPick = { points ->
                val keys = listOf("tl_x", "tl_y", "tr_x", "tr_y", "br_x", "br_y", "bl_x", "bl_y")
                val coords = points.flatMap { listOf(it.x, it.y) }
                keys.zip(coords).forEach { (key, v) ->
                    onChange(key, String.format(Locale.US, "%.2f", v))
                }
                onChange("corner_mode", "manual")
                pickingDocumentCorners = false
            }
        )
    }
    val needsPoint = method.methodId == "region_growing"
    val needsRectangle = method.methodId == "grabcut_foreground"
    if (pickingGeometry && originalBitmap != null && (needsPoint || needsRectangle)) {
        SegmentationGeometryPickerDialog(
            bitmap = originalBitmap,
            rectangle = needsRectangle,
            onDismiss = { pickingGeometry = false },
            onPick = { a, b ->
                fun fmt(v: Float) = String.format(Locale.US, "%.2f", v)
                if (needsPoint) {
                    onChange("seed_x_percent", fmt(a.x))
                    onChange("seed_y_percent", fmt(a.y))
                } else if (b != null) {
                    onChange("rect_left", fmt(minOf(a.x, b.x)))
                    onChange("rect_top", fmt(minOf(a.y, b.y)))
                    onChange("rect_right", fmt(maxOf(a.x, b.x)))
                    onChange("rect_bottom", fmt(maxOf(a.y, b.y)))
                }
                pickingGeometry = false
            }
        )
    }
    if (pickingNeutral && originalBitmap != null) {
        PixelPickerDialog(
            bitmap = originalBitmap,
            sampleRadius = 2,
            onDismiss = { pickingNeutral = false },
            onPickColor = { color ->
                onChange("neutral_hex", color)
                pickingNeutral = false
            }
        )
    }
    val grouped = method.parameters.groupBy { it.group.ifBlank { "Основные параметры" } }

    Column(modifier = Modifier.fillMaxSize().safeDrawingPadding()) {
        Column(
            modifier = Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            TextButton(onClick = onBack, enabled = !loading) { Text("‹ К методам") }
            Text(method.nameRu, style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.SemiBold)
            Text(method.descriptionRu, style = MaterialTheme.typography.bodyMedium)
            Text(method.category, style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.primary)

            if (requiresPair) {
                ImagePairSelectionCard(
                    firstBitmap = originalBitmap,
                    secondBitmap = secondBitmap,
                    secondSelected = secondImageUri != null,
                    secondImageSource = secondImageSource,
                    enabled = !loading,
                    onPickSecondGallery = onPickSecondGalleryImage,
                    onPickSecondAsset = onPickSecondAssetImage,
                    onClearSecond = onClearSecondGalleryImage
                )
            }

            if (requiresPair) {
                Text("Линии: сопоставленные признаки на A (слева) и B (справа). " +
                     "Для выравнивания используется RANSAC и числовая оценка согласованности; " +
                     "плохие соответствия не должны приводить к случайной деформации.",
                     style = MaterialTheme.typography.bodySmall,
                     color = MaterialTheme.colorScheme.primary)
            }
            if (documentCorners && originalBitmap != null) {
                OutlinedButton(onClick = { pickingDocumentCorners = true }, enabled = !loading,
                    modifier = Modifier.fillMaxWidth()) {
                    Text("Указать четыре угла листа на фото")
                }
                Text("Порядок: верхний левый → верхний правый → нижний правый → нижний левый. " +
                    "Координаты записываются в процентах от исходного файла.",
                    style = MaterialTheme.typography.bodySmall)
            }
            if (method.methodId == "ocr_extract_text") {
                Text("Для OCR на компьютере должен быть установлен Tesseract с выбранным языком. " +
                    "После обработки распознанный текст можно скопировать на экране результата.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.primary)
            }
            if ((needsPoint || needsRectangle) && originalBitmap != null) {
                OutlinedButton(onClick = { pickingGeometry = true }, enabled = !loading,
                    modifier = Modifier.fillMaxWidth()) {
                    Text(if (needsPoint) "Выбрать точку на фотографии" else "Выделить прямоугольник на фотографии")
                }
                Text("Координаты задаются в процентах от оригинала и не зависят от масштаба предпросмотра.",
                    style = MaterialTheme.typography.bodySmall)
            }
            if (method.methodId == "connected_components") {
                Text("После обработки на экране результата появится количество объектов и площади в пикселях.",
                    style = MaterialTheme.typography.bodySmall)
            }
            if (method.methodId == "grabcut_foreground" || method.methodId == "brightness_alpha") {
                Text("Результат: PNG с прозрачностью. Качество зависит от контраста фона и объекта.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.primary)
            }

            if ("MASK" in method.outputTypes) {
                Card(colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.secondaryContainer.copy(alpha = 0.55f))) {
                    Column(modifier = Modifier.padding(14.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text("Результат: бинарная маска", style = MaterialTheme.typography.titleSmall)
                        Text("Белые области (255) считаются объектами, чёрные (0) — фоном. " +
                             "Инверсия меняет их местами. Маска сохраняется как PNG без JPEG-артефактов; " +
                             "прозрачность исходной фотографии в маску не переносится.",
                            style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
            if ("ANALYSIS" in method.outputTypes) {
                Text("Результат: графики RGB/серой гистограммы и числовые метрики. " +
                     "Нажмите «График и метрики» на экране результата; изображение не изменяется.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.primary)
            }
            if ("SPECTRUM" in method.outputTypes) {
                Text("Результат: амплитудный FFT-спектр, а не фотография. " +
                     "Нулевой пик скрыт, яркость нормирована по ненулевым отсчётам.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.primary)
            }
            if ("DETAIL" in method.outputTypes) {
                Text("Результат: карта частотных деталей. Серый 128 означает ноль; " +
                     "светлее и темнее — положительные и отрицательные отклонения.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.primary)
            }
            if (method.category == "Ключевые точки" || method.category == "Геометрические объекты") {
                Text("Результат: нанесённые точки, границы или центры. " +
                     "Количество найденных и показанных элементов будет в карточке результата; " +
                     "расстояния и площади — только в пикселях.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.primary)
            }
            if ("OVERLAY" in method.outputTypes && method.category !in setOf("Ключевые точки", "Геометрические объекты", "Документы и сканы")) {
                Text("Результат: контуры поверх исходной фотографии. " +
                     "Поиск зависит от настроек сегментации и порогов.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
            }

            if (method.useCases.isNotEmpty()) {
                Card(colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.35f))) {
                    Column(modifier = Modifier.padding(14.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text("Когда применять", style = MaterialTheme.typography.titleSmall)
                        method.useCases.forEach { Text("• $it", style = MaterialTheme.typography.bodySmall) }
                    }
                }
            }

            if (method.presets.isNotEmpty()) {
                Text("Быстрые настройки", style = MaterialTheme.typography.titleMedium)
                Row(modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    method.presets.forEach { preset ->
                        val parameterValues = preset.parameters.mapValues { (_, v) -> v.asString }
                        FilterChip(
                            selected = parameterValues.all { (k, v) -> (values[k] ?: "") == v },
                            enabled = !loading,
                            onClick = { parameterValues.forEach { (k, v) -> onChange(k, v) } },
                            label = { Text(preset.nameRu) }
                        )
                    }
                }
            }

            Row(modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically) {
                Text("Параметры", style = MaterialTheme.typography.titleMedium)
                TextButton(onClick = {
                    method.parameters.forEach { onChange(it.key, it.defaultText) }
                }, enabled = !loading) { Text("Сбросить всё") }
            }
            grouped.filterKeys { group ->
                !(documentCorners && group == "Углы листа" &&
                  (values["corner_mode"] ?: "auto") != "manual") &&
                !(method.methodId == "document_scan" && group == "Чёрно-белый режим" &&
                  (values["color_mode"] ?: "bw") != "bw")
            }.forEach { (group, parameters) ->
                Text(group, style = MaterialTheme.typography.titleSmall,
                    color = MaterialTheme.colorScheme.primary)
                parameters.forEach { param ->
                    DynamicParameterControl(
                        parameter = param,
                        value = values[param.key] ?: param.defaultText,
                        onChange = { onChange(param.key, it) },
                        onPickColor = if (param.key == "neutral_hex" && originalBitmap != null) {
                            { pickingNeutral = true }
                        } else null
                    )
                }
            }
            if (method.parameters.isEmpty()) {
                Text("Метод не требует дополнительных параметров.",
                    style = MaterialTheme.typography.bodyMedium)
            }
            if (method.limitations.isNotEmpty()) {
                Card(colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.42f))) {
                    Column(modifier = Modifier.padding(14.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text("Ограничения и артефакты", style = MaterialTheme.typography.titleSmall)
                        method.limitations.forEach { Text("• $it", style = MaterialTheme.typography.bodySmall) }
                    }
                }
            }
        }
        HorizontalDivider()
        Column(modifier = Modifier.fillMaxWidth().padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)) {
            if (missingPair) {
                Text("Выбери вторую фотографию B для сопоставления.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error)
            }
            errors.take(2).forEach { Text(it, style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.error) }
            if (message.startsWith("Ошибка")) {
                Text(message, style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error)
            }
            Button(
                modifier = Modifier.fillMaxWidth(),
                enabled = errors.isEmpty() && !loading && !missingPair,
                onClick = onApply
            ) {
                if (loading) {
                    CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp)
                } else Text("Применить обработку")
            }
        }
    }
}

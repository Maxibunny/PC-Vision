package com.example.pc_vision.ui.screens

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.layout.ContentScale
import coil.compose.AsyncImage
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.example.pc_vision.batch.BatchItem
import com.example.pc_vision.batch.BatchPlan
import com.example.pc_vision.batch.BatchStatus
import com.example.pc_vision.history.SavedPreset
import com.example.pc_vision.network.ServerBatchDto
import com.example.pc_vision.network.dto.MethodDto

/** S11 multi-image processing: one request per item, remaining items continue after individual failures. */
@Composable
internal fun S11BatchScreen(
    methods: List<MethodDto>,
    presets: List<SavedPreset>,
    batch: List<BatchItem>,
    running: Boolean,
    importing: Boolean,
    exporting: Boolean,
    message: String?,
    server: ServerBatchDto?,
    serverBusy: Boolean,
    serverMessage: String?,
    onServerSubmit: (MethodDto?, Map<String, String>) -> Unit,
    onServerRefresh: () -> Unit,
    onServerCancel: () -> Unit,
    onServerRetry: () -> Unit,
    onServerExport: () -> Unit,
    onBack: () -> Unit,
    onGallery: () -> Unit,
    onAsset: () -> Unit,
    onStart: (MethodDto?, Map<String, String>) -> Unit,
    onRetry: (MethodDto?) -> Unit,
    onCancel: () -> Unit,
    onRemove: (String) -> Unit,
    onClear: () -> Unit,
    onExport: () -> Unit,
    onOpenResult: (String) -> Unit
) {
    val available = remember(methods) { methods.filter { "REFERENCE_IMAGE" !in it.inputTypes } }
    var selectedId by rememberSaveable { mutableStateOf("auto_photo_fix") }
    val selected = available.firstOrNull { it.methodId == selectedId } ?: available.firstOrNull()
    var methodDialog by remember { mutableStateOf(false) }
    var methodSearch by remember { mutableStateOf("") }
    var presetId by rememberSaveable { mutableStateOf("") }
    val activePresets = presets.filter { it.methodId == selected?.methodId }
    val chosenPreset = activePresets.firstOrNull { it.id == presetId }
    var width by rememberSaveable { mutableStateOf("640") }
    var height by rememberSaveable { mutableStateOf("480") }
    val resized = selected?.methodId == "resize"
    val targetWidth = width.toIntOrNull()
    val targetHeight = height.toIntOrNull()
    val validSize = !resized || (targetWidth != null && targetHeight != null &&
        targetWidth in 1..4096 && targetHeight in 1..4096 &&
        targetWidth.toLong() * targetHeight.toLong() <= 12_000_000L)
    val disabled = running || importing || exporting || serverBusy
    val done = batch.count { BatchPlan.isFinished(it.status) }
    val saved = batch.count { it.status == BatchStatus.SAVED }
    val canRetry = batch.any { BatchPlan.pendingForRetry(it.status) }

    if (methodDialog) {
        AlertDialog(
            onDismissRequest = { methodDialog = false },
            title = { Text("Выбрать метод для всех фото") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(value = methodSearch, onValueChange = { methodSearch = it.take(70) },
                        label = { Text("Поиск метода") }, singleLine = true)
                    LazyColumn(modifier = Modifier.heightIn(max = 330.dp)) {
                        items(available.filter {
                            methodSearch.isBlank() || it.nameRu.contains(methodSearch, ignoreCase = true)
                                || it.methodId.contains(methodSearch, ignoreCase = true)
                        }, key = { it.methodId }) { method ->
                            TextButton(modifier = Modifier.fillMaxWidth(), onClick = {
                                selectedId = method.methodId
                                presetId = ""
                                if (method.methodId == "resize") {
                                    width = method.parameters.firstOrNull { it.key == "width" }?.defaultText ?: "640"
                                    height = method.parameters.firstOrNull { it.key == "height" }?.defaultText ?: "480"
                                }
                                methodDialog = false
                            }) { Text(method.nameRu, modifier = Modifier.fillMaxWidth()) }
                        }
                    }
                }
            },
            confirmButton = { TextButton(onClick = { methodDialog = false }) { Text("Закрыть") } }
        )
    }

    LazyColumn(modifier = Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding(),
        contentPadding = PaddingValues(horizontal = 20.dp, vertical = 16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                ScreenTopBar(title = "Пакетная обработка", onBack = onBack)
                Text("До 12 фото в одной очереди. Каждый файл обрабатывается независимо. " +
                    "Успешные результаты сразу сохраняются в «Истории обработки».",
                    style = MaterialTheme.typography.bodySmall, color = TextSecondary)
                OutlinedButton(onClick = onGallery, modifier = Modifier.fillMaxWidth(), enabled = !disabled && batch.size < BatchPlan.MAX_IMAGES) {
                    Text("Добавить фото из галереи (несколько)")
                }
                OutlinedButton(onClick = onAsset, modifier = Modifier.fillMaxWidth(), enabled = !disabled && batch.size < BatchPlan.MAX_IMAGES) {
                    Text("Добавить встроенный спрайт")
                }
                HorizontalDivider()
                Text("Один метод для всей очереди", fontWeight = FontWeight.Bold)
                OutlinedButton(onClick = { methodSearch = ""; methodDialog = true },
                    modifier = Modifier.fillMaxWidth(), enabled = !disabled && available.isNotEmpty()) {
                    Text(selected?.nameRu ?: "Загрузите каталог Django")
                }
                if (resized) {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(value = width, onValueChange = { width = it.filter(Char::isDigit).take(4) },
                            label = { Text("Ширина, px") }, singleLine = true, modifier = Modifier.weight(1f))
                        OutlinedTextField(value = height, onValueChange = { height = it.filter(Char::isDigit).take(4) },
                            label = { Text("Высота, px") }, singleLine = true, modifier = Modifier.weight(1f))
                    }
                    if (!validSize) Text("Размер: 1–4096 px на сторону, не более 12 млн пикселей", color = MaterialTheme.colorScheme.error)
                }
                if (activePresets.isNotEmpty()) {
                    Text("Пресет параметров", style = MaterialTheme.typography.labelLarge)
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        FilterChip(selected = chosenPreset == null, onClick = {
                            presetId = ""
                            if (resized) {
                                width = selected?.parameters?.firstOrNull { it.key == "width" }?.defaultText ?: "640"
                                height = selected?.parameters?.firstOrNull { it.key == "height" }?.defaultText ?: "480"
                            }
                        }, label = { Text("По умолчанию") })
                    }
                    activePresets.forEach { preset ->
                        FilterChip(selected = chosenPreset?.id == preset.id,
                            onClick = {
                                presetId = preset.id
                                if (resized) {
                                    width = preset.parameters["width"] ?: width
                                    height = preset.parameters["height"] ?: height
                                }
                            }, label = { Text(preset.name.take(35)) })
                    }
                }
                val config = (chosenPreset?.parameters ?: emptyMap()) +
                    if (resized) mapOf("width" to width, "height" to height) else emptyMap()
                Button(onClick = { onStart(selected, config) }, modifier = Modifier.fillMaxWidth(),
                    enabled = !disabled && selected != null && batch.any { it.status == BatchStatus.QUEUED } && validSize) {
                    Text("Обработать ожидающие фото")
                }
                HorizontalDivider()
                Text("Серверная очередь · сохраняется после перезапуска",
                    style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Text("Для выполнения откройте на компьютере 03_START_BATCH_WORKER.cmd. " +
                    "Фотографии останутся на Django-сервере; последний номер задания сохраняется в приложении.",
                    style = MaterialTheme.typography.bodySmall, color = TextSecondary)
                Button(onClick = { onServerSubmit(selected, config) },
                    enabled = !disabled && selected != null && batch.isNotEmpty() && validSize,
                    modifier = Modifier.fillMaxWidth()) {
                    Text(if (serverBusy) "Отправка..." else "Передать выбранные фото на сервер")
                }
                if (server != null) {
                    Text("Задание: ${server.id.take(8)} · ${server.status}",
                        style = MaterialTheme.typography.bodyMedium)
                    LinearProgressIndicator(progress = {
                        if (server.total == 0) 0f else server.finished.toFloat() / server.total
                    }, modifier = Modifier.fillMaxWidth())
                    Text("${server.finished}/${server.total}; готово: ${server.saved}; ошибок: ${server.failed}",
                        style = MaterialTheme.typography.bodySmall, color = TextSecondary)
                    server.items.forEach { item ->
                        Text("${item.index}. ${item.name.take(36)} — ${item.status}" +
                            (item.error?.takeIf { it.isNotBlank() }?.let { ": $it" } ?: ""),
                            style = MaterialTheme.typography.bodySmall,
                            color = if (item.status == "failed") MaterialTheme.colorScheme.error else TextSecondary)
                    }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    OutlinedButton(onClick = onServerRefresh, enabled = !serverBusy,
                        modifier = Modifier.weight(1f)) { Text("Обновить") }
                    OutlinedButton(onClick = onServerCancel,
                        enabled = !serverBusy && (server?.status == "queued" || server?.status == "running"),
                        modifier = Modifier.weight(1f)) { Text("Отменить") }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    OutlinedButton(onClick = onServerRetry,
                        enabled = !serverBusy && server != null && server.failed + server.cancelled > 0 &&
                            server.status != "running",
                        modifier = Modifier.weight(1f)) { Text("Повторить ошибки") }
                    OutlinedButton(onClick = onServerExport,
                        enabled = !serverBusy && server != null && server.saved > 0,
                        modifier = Modifier.weight(1f)) { Text("Скачать ZIP") }
                }
                if (!serverMessage.isNullOrBlank()) Text(serverMessage,
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.primary)
                HorizontalDivider()
                Text("Локальная очередь · только на телефоне", style = MaterialTheme.typography.titleMedium)
                if (running) {
                    OutlinedButton(onClick = onCancel, modifier = Modifier.fillMaxWidth()) {
                        Text("Остановить очередь")
                    }
                } else if (canRetry) {
                    OutlinedButton(onClick = { onRetry(selected) }, modifier = Modifier.fillMaxWidth(),
                        enabled = !disabled) { Text("Повторить ошибки и отменённые") }
                }
                if (batch.isNotEmpty()) {
                    val progress = done.toFloat() / batch.size
                    LinearProgressIndicator(progress = { progress }, modifier = Modifier.fillMaxWidth())
                    Text("Завершено: $done/${batch.size}; успешно: $saved", style = MaterialTheme.typography.bodyMedium)
                }
                if (!message.isNullOrBlank()) Text(message, color = MaterialTheme.colorScheme.primary,
                    style = MaterialTheme.typography.bodySmall)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = onExport, modifier = Modifier.weight(1f), enabled = !disabled && saved > 0) {
                        Text(if (exporting) "Экспорт..." else "Сохранить ZIP")
                    }
                    TextButton(onClick = onClear, modifier = Modifier.weight(1f),
                        enabled = !disabled && batch.isNotEmpty()) { Text("Очистить список") }
                }
                HorizontalDivider()
                Text("Фотографии (${batch.size}/${BatchPlan.MAX_IMAGES})",
                    style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            }
        }
        items(batch, key = { it.id }) { item ->
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        AsyncImage(model = item.source, contentDescription = item.title,
                            contentScale = ContentScale.Crop, modifier = Modifier.size(52.dp))
                        Text(item.title, fontWeight = FontWeight.Medium)
                    }
                    Text(when (item.status) {
                        BatchStatus.QUEUED -> "Ожидает"
                        BatchStatus.RUNNING -> "Обрабатывается"
                        BatchStatus.SAVED -> "Сохранено в историю"
                        BatchStatus.FAILED -> "Ошибка: ${item.error.orEmpty()}"
                        BatchStatus.CANCELLED -> "Отменено"
                    }, color = if (item.status == BatchStatus.FAILED) MaterialTheme.colorScheme.error
                        else TextSecondary, style = MaterialTheme.typography.bodySmall)
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        item.versionId?.let { version ->
                            TextButton(onClick = { onOpenResult(version) }) { Text("Открыть результат") }
                        }
                        Spacer(modifier = Modifier.weight(1f))
                        TextButton(onClick = { onRemove(item.id) }, enabled = !disabled) { Text("Удалить из списка") }
                    }
                }
            }
        }
    }
}


package com.example.pc_vision.ui.screens

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import coil.compose.AsyncImage
import com.example.pc_vision.history.HistoryNavigation
import com.example.pc_vision.history.HistoryVersion
import com.example.pc_vision.history.SavedPreset
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** S11 offline-first, virtualized image history; never load all thumbnails at once. */
@Composable
internal fun S11HistoryScreen(
    versions: List<HistoryVersion>,
    presets: List<SavedPreset>,
    activeId: String?,
    activeSessionId: String,
    message: String?,
    hasSelectedImage: Boolean,
    onBack: () -> Unit,
    onOpen: (String) -> Unit,
    onOriginal: (String) -> Unit,
    onUndo: () -> Unit,
    onRedo: () -> Unit,
    onFavorite: (String) -> Unit,
    onDeleteVersion: (String) -> Unit,
    onMakePreset: (String, String) -> Unit,
    onApplyPreset: (String, Map<String, String>) -> Unit,
    onDeletePreset: (String) -> Unit
) {
    val context = LocalContext.current
    var favoritesOnly by remember { mutableStateOf(false) }
    var deleteConfirmation by remember { mutableStateOf<String?>(null) }
    var presetTarget by remember { mutableStateOf<HistoryVersion?>(null) }
    var presetName by remember { mutableStateOf("") }
    val sorted = versions.asReversed().filter { !favoritesOnly || it.favorite }
    val formatter = remember { SimpleDateFormat("dd.MM.yyyy, HH:mm", Locale("ru", "RU")) }
    val canUndo = activeId != null && versions.any { it.id == activeId }
    val canRedo = HistoryNavigation.redoId(activeId, activeSessionId, versions) != null

    presetTarget?.let { version ->
        AlertDialog(
            onDismissRequest = { presetTarget = null },
            title = { Text("Название пресета") },
            text = {
                OutlinedTextField(value = presetName, onValueChange = { presetName = it.take(60) },
                    label = { Text("Имя") }, singleLine = true)
            },
            confirmButton = {
                TextButton(onClick = {
                    onMakePreset(version.id, presetName.trim())
                    presetTarget = null
                }, enabled = presetName.isNotBlank()) { Text("Сохранить") }
            },
            dismissButton = { TextButton(onClick = { presetTarget = null }) { Text("Отмена") } }
        )
    }

    deleteConfirmation?.let { id ->
        AlertDialog(
            onDismissRequest = { deleteConfirmation = null },
            title = { Text("Удалить версию?") },
            text = { Text("Результат будет удалён из памяти приложения. Отменить удаление нельзя.") },
            confirmButton = {
                TextButton(onClick = {
                    deleteConfirmation = null
                    onDeleteVersion(id)
                }) { Text("Удалить") }
            },
            dismissButton = { TextButton(onClick = { deleteConfirmation = null }) { Text("Отмена") } }
        )
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding(),
        contentPadding = PaddingValues(horizontal = 20.dp, vertical = 16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                ScreenTopBar(title = "История и пресеты", onBack = onBack)
                Text("Результаты доступны без Django. Оригинал не изменяется при откате.",
                    style = MaterialTheme.typography.bodySmall, color = TextSecondary)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                    OutlinedButton(onClick = onUndo, enabled = canUndo, modifier = Modifier.weight(1f)) {
                        Text("↶ Отменить")
                    }
                    OutlinedButton(onClick = onRedo, enabled = canRedo, modifier = Modifier.weight(1f)) {
                        Text("↷ Повторить")
                    }
                }
                versions.firstOrNull { it.sessionId == activeSessionId }?.let { record ->
                    TextButton(onClick = { onOriginal(record.sessionId) }) {
                        Text("Открыть оригинал текущего фото")
                    }
                }
                if (!message.isNullOrBlank()) {
                    Text(message, color = MaterialTheme.colorScheme.primary,
                        style = MaterialTheme.typography.bodySmall)
                }
                HorizontalDivider()
                Text("Сохранённые версии (${versions.size})",
                    style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Checkbox(checked = favoritesOnly, onCheckedChange = { favoritesOnly = it })
                    Text("Только избранное", style = MaterialTheme.typography.bodyMedium)
                }
                if (sorted.isEmpty()) Text("Нет сохранённых результатов.", color = TextSecondary)
            }
        }
        items(sorted, key = { it.id }) { record ->
            ElevatedCard(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        AsyncImage(
                            model = File(context.filesDir, "pcvision_history/${record.resultFile}"),
                            contentDescription = "Миниатюра версии",
                            modifier = Modifier.size(72.dp), contentScale = ContentScale.Crop
                        )
                        Column(modifier = Modifier.weight(1f)) {
                            Text(record.title, fontWeight = FontWeight.SemiBold,
                                style = MaterialTheme.typography.bodyMedium)
                            Text(formatter.format(Date(record.createdAt)),
                                color = TextSecondary, style = MaterialTheme.typography.bodySmall)
                            if (record.id == activeId) {
                                Text("Текущая версия", color = MaterialTheme.colorScheme.primary,
                                    style = MaterialTheme.typography.labelSmall)
                            }
                        }
                        TextButton(onClick = { onFavorite(record.id) }) {
                            Text(if (record.favorite) "★" else "☆")
                        }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(onClick = { onOpen(record.id) }, modifier = Modifier.weight(1f)) {
                            Text("Открыть")
                        }
                        OutlinedButton(onClick = { onApplyPreset(record.methodId, record.parameters) },
                            enabled = hasSelectedImage, modifier = Modifier.weight(1f)) {
                            Text("Параметры")
                        }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        TextButton(onClick = {
                            presetName = record.title.take(60)
                            presetTarget = record
                        }) { Text("В пресеты") }
                        Spacer(Modifier.weight(1f))
                        TextButton(onClick = { deleteConfirmation = record.id }) { Text("Удалить") }
                    }
                }
            }
        }
        item {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                HorizontalDivider()
                Text("Мои пресеты (${presets.size})", style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold)
                Text("Пресет хранит параметры, но не фото. Выберите фото A или откройте версию.",
                    color = TextSecondary, style = MaterialTheme.typography.bodySmall)
                if (presets.isEmpty()) Text("Пресетов ещё нет.", color = TextSecondary)
            }
        }
        items(presets.asReversed(), key = { it.id }) { preset ->
            ElevatedCard(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text(preset.name, fontWeight = FontWeight.SemiBold)
                    Text(preset.methodId, color = TextSecondary,
                        style = MaterialTheme.typography.bodySmall)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(onClick = { onApplyPreset(preset.methodId, preset.parameters) },
                            enabled = hasSelectedImage, modifier = Modifier.weight(1f)) {
                            Text("Настроить и применить")
                        }
                        TextButton(onClick = { onDeletePreset(preset.id) }) { Text("Удалить") }
                    }
                }
            }
        }
        item {
            Text("Приватное хранилище Android. При удалении приложения или очистке его данных история пропадёт.",
                color = TextSecondary, style = MaterialTheme.typography.bodySmall)
        }
    }
}

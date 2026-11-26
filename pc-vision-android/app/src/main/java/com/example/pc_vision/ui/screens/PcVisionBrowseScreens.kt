package com.example.pc_vision.ui.screens

import android.graphics.Bitmap
import android.net.Uri
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.OutlinedButton
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.graphics.Color
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp

/** Главный экран и список методов: только UI и события. */
@Composable
internal fun MainDesignScreen(
    selectedImageUri: Uri?,
    originalBitmap: Bitmap?,
    groups: List<DesignMethodGroup>,
    message: String,
    isLoading: Boolean,
    isBackendOnline: Boolean,
    backendStatusMessage: String,
    onCheckBackend: () -> Unit,
    onPickImage: () -> Unit,
    onPickGalleryImage: () -> Unit,
    onOpenHistory: () -> Unit,
    onOpenBatch: () -> Unit,
    onOpenAi: () -> Unit,
    onOpenProjects: () -> Unit,
    onOpenGroup: (DesignMethodGroup) -> Unit
) {
    var catalogExpanded by rememberSaveable { mutableStateOf(false) }
    val hasPhoto = selectedImageUri != null
    Column(
        modifier = Modifier
            .fillMaxSize()
            .statusBarsPadding()
            .navigationBarsPadding()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 20.dp)
            .padding(top = 22.dp, bottom = 28.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Text("PC VISION", style = MaterialTheme.typography.labelMedium,
            fontWeight = FontWeight.SemiBold, color = Accent)
        Text("Твоя фотолаборатория", style = MaterialTheme.typography.headlineMedium,
            fontWeight = FontWeight.Bold, color = TextPrimary)
        Text("Один снимок. Любое число версий. Полный контроль.",
            style = MaterialTheme.typography.bodyMedium, color = TextSecondary)

        BackendStatusCard(
            isOnline = isBackendOnline,
            text = if (isBackendOnline) "Сервер подключён" else backendStatusMessage,
            onRetry = onCheckBackend
        )

        ImageInfoCard(bitmap = originalBitmap, hasImage = hasPhoto, onPickImage = onPickImage)
        OutlinedButton(onClick = onPickGalleryImage, modifier = Modifier.fillMaxWidth()) {
            Text(if (hasPhoto) "Заменить фотографию" else "Выбрать фотографию из галереи")
        }

        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(22.dp),
            colors = CardDefaults.cardColors(containerColor = Color(0xFFEAF2FF))
        ) {
            Column(modifier = Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text("AI-редактирование", style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.Bold, color = TextPrimary)
                Text("Опиши изменения словами. AI подберёт CV-инструменты и покажет шаги обработки.",
                    style = MaterialTheme.typography.bodyMedium, color = TextSecondary)
                Button(onClick = onOpenAi, enabled = hasPhoto && !isLoading,
                    modifier = Modifier.fillMaxWidth()) {
                    Text(if (hasPhoto) "Открыть AI-редактор" else "Сначала выбери фото")
                }
            }
        }

        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            OutlinedButton(onClick = onOpenHistory, modifier = Modifier.weight(1f)) {
                Text("История")
            }
            OutlinedButton(onClick = onOpenBatch, modifier = Modifier.weight(1f)) {
                Text("Пакетная обработка")
            }
        }

        FilledTonalButton(onClick = onOpenProjects, modifier = Modifier.fillMaxWidth()) {
            Text("Проекты и цепочки MCP")
        }

        AnimatedVisibility(visible = message.isNotBlank() || isLoading) {
            StatusCard(text = if (isLoading) "Обработка изображения…" else message,
                isLoading = isLoading, isError = message.startsWith("Ошибка"))
        }

        HorizontalDivider()
        Text("Ручная обработка", style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.Bold, color = TextPrimary)
        Text("Каталог методов открывается по запросу и не загромождает рабочий экран.",
            style = MaterialTheme.typography.bodySmall, color = TextSecondary)
        OutlinedButton(onClick = { catalogExpanded = !catalogExpanded },
            modifier = Modifier.fillMaxWidth()) {
            Text(if (catalogExpanded) "Скрыть каталог (${groups.size} категорий)"
                else "Показать каталог (${groups.size} категорий)")
        }
        AnimatedVisibility(visible = catalogExpanded) {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                groups.forEach { group ->
                    GroupCard(group = group, onClick = { onOpenGroup(group) })
                }
            }
        }
    }
}

@Composable
internal fun MethodsDesignScreen(
    group: DesignMethodGroup?,
    selectedImageUri: Uri?,
    isLoading: Boolean,
    message: String,
    onBack: () -> Unit,
    onRunMethod: (DesignMethod) -> Unit
) {
    val safeGroup = group ?: createDesignGroups().first()

    Column(
        modifier = Modifier
            .fillMaxSize()
            .statusBarsPadding()
            .navigationBarsPadding()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 22.dp)
            .padding(top = 18.dp, bottom = 22.dp),
        verticalArrangement = Arrangement.spacedBy(18.dp)
    ) {
        ScreenTopBar(title = safeGroup.title, onBack = onBack)

        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            modifier = Modifier.fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            CircleIcon(
                icon = safeGroup.icon,
                tint = safeGroup.tint,
                bg = safeGroup.bg,
                size = 58.dp
            )

            Text(
                text = safeGroup.title,
                color = TextPrimary,
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.ExtraBold,
                textAlign = TextAlign.Center
            )

            Text(
                text = "Выберите конкретный метод. Его параметры откроются на следующем экране.",
                color = TextSecondary,
                style = MaterialTheme.typography.bodyMedium,
                textAlign = TextAlign.Center,
                modifier = Modifier.widthIn(max = 300.dp)
            )
        }

        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            safeGroup.methods.forEach { method ->
                MethodCard(
                    method = method,
                    enabled = selectedImageUri != null && !isLoading,
                    onClick = { onRunMethod(method) }
                )
            }
        }

        if (selectedImageUri == null) {
            Text(
                text = "Сначала выберите изображение на главном экране.",
                color = TextSecondary,
                style = MaterialTheme.typography.bodySmall
            )
        }

        if (isLoading || message.startsWith("Ошибка")) {
            StatusCard(
                text = if (isLoading) "Метод применяется..." else message,
                isLoading = isLoading,
                isError = message.startsWith("Ошибка")
            )
        }
    }
}


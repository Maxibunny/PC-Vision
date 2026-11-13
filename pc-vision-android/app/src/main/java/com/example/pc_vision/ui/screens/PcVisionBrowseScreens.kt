package com.example.pc_vision.ui.screens

import android.graphics.Bitmap
import android.net.Uri
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.layout.*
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
    onOpenGroup: (DesignMethodGroup) -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .statusBarsPadding()
            .navigationBarsPadding()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 22.dp)
            .padding(top = 22.dp, bottom = 22.dp),
        verticalArrangement = Arrangement.spacedBy(20.dp)
    ) {
        TopHeader()

        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                text = "Обработка\nизображения",
                color = TextPrimary,
                style = MaterialTheme.typography.headlineLarge,
                fontWeight = FontWeight.ExtraBold
            )

            Text(
                text = "Выберите изображение и метод обработки",
                color = TextSecondary,
                style = MaterialTheme.typography.bodyMedium
            )
        }

        BackendStatusCard(
            isOnline = isBackendOnline,
            text = backendStatusMessage,
            onRetry = onCheckBackend
        )

        ImageInfoCard(
            bitmap = originalBitmap,
            hasImage = selectedImageUri != null,
            onPickImage = onPickImage
        )
        FilledTonalButton(onClick = onPickGalleryImage, modifier = Modifier.fillMaxWidth()) {
            Text("Выбрать фотографию из галереи")
        }

        FilledTonalButton(onClick = onOpenHistory, modifier = Modifier.fillMaxWidth()) {
            Text("История обработки · версии · пресеты")
        }

        FilledTonalButton(onClick = onOpenBatch, modifier = Modifier.fillMaxWidth()) {
            Text("Пакетная обработка · несколько фото · ZIP")
        }
        FilledTonalButton(onClick = onOpenAi, modifier = Modifier.fillMaxWidth()) {
            Text("AI-ассистент · описание и рекомендации по фото")
        }

        AnimatedVisibility(visible = message.isNotBlank() || isLoading) {
            StatusCard(
                text = if (isLoading) "Обработка изображения..." else message,
                isLoading = isLoading,
                isError = message.startsWith("Ошибка")
            )
        }

        Text(
            text = "Методы обработки",
            color = TextPrimary,
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.Bold
        )

        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            groups.forEach { group ->
                GroupCard(group = group, onClick = { onOpenGroup(group) })
            }
        }

        BenefitsBlock()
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


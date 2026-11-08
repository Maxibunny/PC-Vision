package com.example.pc_vision.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

/** Поля HEX и отображение пар цветов. */
@Composable
internal fun ColorPairCard(
    index: Int,
    sourceHex: String,
    targetHex: String,
    canRemove: Boolean,
    canPickPixel: Boolean,
    onSourceChange: (String) -> Unit,
    onTargetChange: (String) -> Unit,
    onPickSourceColor: () -> Unit,
    onPickTargetColor: () -> Unit,
    onPickSourceFromImage: () -> Unit,
    onRemove: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(24.dp),
        colors = CardDefaults.cardColors(containerColor = CardWhite)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    text = "Пара цветов ${index + 1}",
                    color = TextPrimary,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.weight(1f)
                )
                if (canRemove) {
                    Text(
                        text = "Удалить",
                        color = ErrorText,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier.clickable { onRemove() }
                    )
                }
            }

            ColorHexField(
                title = "Опорный цвет",
                value = sourceHex,
                helper = "Цвет, который нужно найти на изображении",
                onValueChange = onSourceChange,
                onOpenColorPicker = onPickSourceColor
            )

            FilledTonalButton(
                onClick = onPickSourceFromImage,
                enabled = canPickPixel,
                modifier = Modifier
                    .fillMaxWidth()
                    .height(48.dp),
                shape = RoundedCornerShape(16.dp),
                colors = ButtonDefaults.filledTonalButtonColors(
                    containerColor = SoftBlue,
                    contentColor = Color(0xFF4C93FF),
                    disabledContainerColor = SoftGray,
                    disabledContentColor = TextSecondary
                )
            ) {
                Text(text = "Пипетка: выбрать опорный цвет с изображения", fontWeight = FontWeight.Bold)
            }

            ColorHexField(
                title = "Новый цвет",
                value = targetHex,
                helper = "Цвет, к которому будет смещаться похожая область",
                onValueChange = onTargetChange,
                onOpenColorPicker = onPickTargetColor
            )

            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                ColorPreview(hex = sourceHex, label = "Было")
                ColorPreview(hex = targetHex, label = "Стало")
            }
        }
    }
}

@Composable
private fun ColorHexField(
    title: String,
    value: String,
    helper: String,
    onValueChange: (String) -> Unit,
    onOpenColorPicker: () -> Unit
) {
    Column(verticalArrangement = Arrangement.spacedBy(7.dp)) {
        Text(
            text = title,
            color = TextPrimary,
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.Bold
        )

        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                modifier = Modifier
                    .size(42.dp)
                    .clip(CircleShape)
                    .background(parseComposeColor(value))
                    .clickable { onOpenColorPicker() }
            )

            Spacer(modifier = Modifier.width(10.dp))

            OutlinedTextField(
                value = value,
                onValueChange = onValueChange,
                modifier = Modifier.weight(1f),
                label = { Text("#RRGGBB") },
                singleLine = true,
                shape = RoundedCornerShape(16.dp)
            )
        }

        Text(text = helper, color = TextSecondary, style = MaterialTheme.typography.bodySmall)
    }
}


package com.example.pc_vision.ui.screens

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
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
import androidx.compose.ui.unit.dp
import com.example.pc_vision.network.FeatureMetrics

/** Compact detector counts; expand on demand without shrinking the image preview. */
@Composable
internal fun FeatureMetricsPanel(data: FeatureMetrics) {
    var expanded by remember(data) { mutableStateOf(false) }
    val caption = when (data.kind) {
        "keypoints" -> "Ключевые точки"
        "lines" -> "Отрезки прямых"
        "circles" -> "Окружности"
        "shapes" -> "Геометрические фигуры"
        "matches" -> "Совпадения двух изображений"
        "alignment" -> "Гомография: выравнивание"
        "document" -> "Контур документа"
        "text_regions" -> "Кандидаты текстовых блоков"
        "ocr" -> "OCR: распознанные слова"
        else -> "Найденные элементы"
    }
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(horizontal = 14.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(3.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(caption, style = MaterialTheme.typography.titleSmall)
                    Text(when (data.kind) {
                        "alignment" -> "Кандидатов: ${data.count} · согласовано: ${data.drawnCount}"
                        "matches" -> "Кандидатов: ${data.count} · показано линий: ${data.drawnCount}"
                        else -> "Найдено: ${data.count} · показано: ${data.drawnCount}"
                    },
                        style = MaterialTheme.typography.bodySmall)
                }
                TextButton(onClick = { expanded = !expanded }) {
                    Text(if (expanded) "Скрыть" else "Подробности")
                }
            }
            AnimatedVisibility(visible = expanded) {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    data.details.forEach { item ->
                        Text("${item.label}: ${item.value}", style = MaterialTheme.typography.bodySmall)
                    }
                    Text(if (data.kind in setOf("matches", "alignment")) {
                        "Совпадения — геометрические признаки, а не доказательство того, " +
                        "что изображения одной сцены. Ошибка измеряется в пикселях."
                    } else "Размеры — px, площади — px². Число найденных элементов " +
                         "не равно числу смысловых объектов.",
                         style = MaterialTheme.typography.bodySmall,
                         color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

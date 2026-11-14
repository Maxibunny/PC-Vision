package com.example.pc_vision.ui.screens

import androidx.compose.foundation.layout.*
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.example.pc_vision.network.NeuralStatusDto
import kotlin.math.roundToInt

/** Separate S17 AI model section. Uninstalled models never have an active Run button. */
@Composable
internal fun S17NeuralPanel(
    hasImage: Boolean,
    status: NeuralStatusDto?,
    busy: Boolean,
    notice: String,
    onRefresh: () -> Unit,
    onRun: (String, Map<String, String>) -> Unit,
    onCancel: () -> Unit
) {
    val selected = remember { mutableStateMapOf<String, Double>() }
    LaunchedEffect(Unit) { onRefresh() }
    Column(verticalArrangement = Arrangement.spacedBy(9.dp)) {
        Text("S17 · Нейросетевые методы (ONNX)", style = MaterialTheme.typography.titleMedium)
        Text("Отдельные AI-модели. Не входят в 117 классических CV-фильтров. " +
             "Это НЕ генеративное редактирование картинки.", style = MaterialTheme.typography.bodySmall)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick = onRefresh, enabled = !busy) { Text("Проверить модели") }
            if (busy) OutlinedButton(onClick = onCancel) { Text("Отмена") }
        }
        Text(notice, style = MaterialTheme.typography.bodySmall)
        if (status == null) Text("Каталог пока не загружен. Запустите Django.")
        status?.operations?.forEach { op ->
            Column(modifier = Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(op.nameRu, style = MaterialTheme.typography.titleSmall)
                Text("${op.category} · ${op.model} · ${op.license}", style = MaterialTheme.typography.labelSmall)
                Text(op.descriptionRu, style = MaterialTheme.typography.bodySmall)
                Text("Ограничения: ${op.limitations}", style = MaterialTheme.typography.bodySmall)
                Text("Требования: ${op.hardware}", style = MaterialTheme.typography.bodySmall)
                if (!op.ready) {
                    Text("Не установлена. Запустите 11_SETUP_NEURAL_MODELS.cmd на Windows.",
                        color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                }
                op.parameters.forEach { p ->
                    val id = "${op.methodId}/${p.key}"
                    val value = (selected[id] ?: p.default).coerceIn(p.min, p.max)
                    Text("${p.nameRu}: ${if (p.type == "integer") value.roundToInt().toString() else "%.2f".format(java.util.Locale.US, value)}",
                        style = MaterialTheme.typography.labelMedium)
                    Slider(value = value.toFloat(),
                        onValueChange = { selected[id] = if (p.type == "integer") it.roundToInt().toDouble() else it.toDouble() },
                        valueRange = p.min.toFloat()..p.max.toFloat(), enabled = op.ready && !busy)
                }
                Button(onClick = {
                    val params = op.parameters.associate { p ->
                        p.key to (selected["${op.methodId}/${p.key}"] ?: p.default).toString()
                    }
                    onRun(op.methodId, params)
                }, enabled = hasImage && op.ready && !busy) {
                    Text(if (op.ready) "Запустить AI-модель" else "Модель не установлена")
                }
            }
        }
        if (status != null && !status.runtimeAvailable)
            Text("ONNX Runtime отсутствует. Установка: 11_SETUP_NEURAL_MODELS.cmd",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
    }
}

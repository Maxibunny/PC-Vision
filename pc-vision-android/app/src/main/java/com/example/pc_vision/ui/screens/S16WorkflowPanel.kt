package com.example.pc_vision.ui.screens

import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.example.pc_vision.network.AiWorkflowLogEntry
import com.example.pc_vision.network.AiWorkflowPlanDto

/** S16: supervised pipeline with result/assessment after each MCP execution. */
@Composable
internal fun S16WorkflowPanel(
    hasImage: Boolean, plan: AiWorkflowPlanDto?, busy: Boolean, notice: String,
    logs: List<AiWorkflowLogEntry>, previous: Bitmap?, preview: Bitmap?,
    onPropose: (String) -> Unit, onNext: () -> Unit, onCancel: () -> Unit,
    onOpenResult: () -> Unit
) {
    var request by remember { mutableStateOf("") }
    Column(
        modifier = Modifier.fillMaxWidth().background(
            MaterialTheme.colorScheme.tertiaryContainer.copy(alpha = 0.48f),
            RoundedCornerShape(18.dp)
        ).padding(14.dp), verticalArrangement = Arrangement.spacedBy(9.dp)
    ) {
        Text("S16 · Многошаговая AI-обработка", style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.Bold)
        Text("Модель предлагает 2–3 CV-метода. Вы подтверждаете каждый шаг; результат сохраняется в истории. " +
            "Оценка «лучше/хуже» — мнение модели, не объективная гарантия.",
            style = MaterialTheme.typography.bodySmall)
        OutlinedTextField(
            value = request,
            onValueChange = { if (it.length <= 600) request = it },
            label = { Text("Задача для цепочки") },
            placeholder = { Text("Убери шум, осветли тени и слегка повысь резкость") },
            modifier = Modifier.fillMaxWidth(), enabled = !busy,
            minLines = 2, maxLines = 3
        )
        Button(onClick = { onPropose(request) },
            enabled = hasImage && !busy && request.isNotBlank(), modifier = Modifier.fillMaxWidth()) {
            Text("Построить план из 2–3 шагов")
        }
        Text(notice, style = MaterialTheme.typography.bodySmall)
        if (plan != null) {
            Text("План обработки", fontWeight = FontWeight.Bold)
            plan.steps.forEachIndexed { index, step ->
                Column {
                    Text("${index + 1}. ${step.nameRu} · ${step.category}",
                        fontWeight = FontWeight.Medium)
                    Text("MCP: ${step.toolName}", style = MaterialTheme.typography.bodySmall)
                    if (step.reason.isNotBlank()) Text(step.reason, style = MaterialTheme.typography.bodySmall)
                    Text(step.parameters.entries.joinToString(", ") { "${it.key}=${it.value}" },
                        style = MaterialTheme.typography.bodySmall)
                }
            }
            if (plan.downscaled) {
                Text("Внимание: MCP уменьшит исходное фото до ${plan.workingSize.joinToString("×")} px. " +
                    "Финальное разрешение может быть меньше оригинала.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error)
            }
            if (logs.size < plan.steps.size && (logs.isEmpty() || logs.last().accepted)) {
                Button(onClick = onNext, enabled = !busy, modifier = Modifier.fillMaxWidth()) {
                    Text(if (busy) "Выполнение и оценка..." else
                        "${if (logs.isEmpty()) "Подтвердить" else "Продолжить"} шаг ${logs.size + 1} из ${plan.steps.size}")
                }
            }
        }
        if (logs.isNotEmpty()) {
            Text("Журнал выполненных шагов", fontWeight = FontWeight.Bold)
            logs.forEach { item ->
                val verdict = when (item.verdict) {
                    "better" -> "лучше (мнение AI)"
                    "worse" -> "хуже (мнение AI)"
                    else -> "неопределённо"
                }
                Column(modifier = Modifier.fillMaxWidth().background(
                    MaterialTheme.colorScheme.surfaceVariant, RoundedCornerShape(10.dp)
                ).padding(9.dp)) {
                    Text("${item.step}. ${item.title} — $verdict", fontWeight = FontWeight.Medium)
                    Text(if (item.accepted) "Принят и сохранён" else "Отклонён; предыдущая версия сохранена",
                        style = MaterialTheme.typography.bodySmall)
                    if (item.reason.isNotBlank()) Text(item.reason, style = MaterialTheme.typography.bodySmall)
                    if (item.mse != null) Text("MSE: ${item.mse}; PSNR: ${item.psnrDb ?: "∞"} дБ (разница пикселей, НЕ качество)",
                        style = MaterialTheme.typography.bodySmall)
                }
            }
        }
        if (previous != null && preview != null) {
            Text("Последний принятый шаг: до / после", fontWeight = FontWeight.Bold)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                Image(previous.asImageBitmap(), "Перед последним шагом", Modifier.weight(1f).height(135.dp),
                    contentScale = ContentScale.Fit)
                Image(preview.asImageBitmap(), "После последнего шага", Modifier.weight(1f).height(135.dp),
                    contentScale = ContentScale.Fit)
            }
        }
        if (preview != null) {
            OutlinedButton(onClick = onOpenResult, enabled = !busy,
                modifier = Modifier.fillMaxWidth()) { Text("Открыть последний сохранённый результат") }
        }
        if (busy || (plan != null && logs.size < plan.steps.size)) {
            OutlinedButton(onClick = onCancel, modifier = Modifier.fillMaxWidth()) {
                Text("Остановить цепочку")
            }
        }
    }
}

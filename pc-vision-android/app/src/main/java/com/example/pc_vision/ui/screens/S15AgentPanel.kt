package com.example.pc_vision.ui.screens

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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.example.pc_vision.network.AiAgentPlanDto

/** S15: tools are not executed until the user approves the signed proposal. */
@Composable
internal fun S15AgentPanel(
    hasImage: Boolean, plan: AiAgentPlanDto?, busy: Boolean, notice: String,
    onPropose: (String) -> Unit, onExecute: () -> Unit, onCancel: () -> Unit
) {
    var request by remember { mutableStateOf("") }
    Column(modifier = Modifier.fillMaxWidth().background(
        MaterialTheme.colorScheme.secondaryContainer.copy(alpha = 0.55f),
        RoundedCornerShape(18.dp)).padding(14.dp), verticalArrangement = Arrangement.spacedBy(9.dp)) {
        Text("S15 · AI-агент через MCP", style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.Bold)
        Text("Модель выбирает один CV-метод и параметры. До вашего подтверждения изображение не меняется.",
            style = MaterialTheme.typography.bodySmall)
        OutlinedTextField(
            value = request,
            onValueChange = { if (it.length <= 600) request = it },
            modifier = Modifier.fillMaxWidth(),
            label = { Text("Что сделать с фотографией?") },
            placeholder = { Text("Убери шум, но сохрани границы") },
            enabled = !busy,
            minLines = 2, maxLines = 3
        )
        Button(
            onClick = { onPropose(request) },
            enabled = hasImage && !busy && request.isNotBlank(),
            modifier = Modifier.fillMaxWidth()
        ) { Text(if (busy && plan == null) "Модель выбирает метод..." else "Предложить метод через AI") }
        Text(notice, style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant)
        if (plan != null) {
            Text("Выбранный метод: ${plan.nameRu}", fontWeight = FontWeight.Bold)
            Text("Вкладка Android: ${plan.category}", style = MaterialTheme.typography.bodySmall)
            Text("MCP: ${plan.toolName}", style = MaterialTheme.typography.bodySmall)
            if (plan.reason.isNotBlank()) Text("Причина: ${plan.reason}")
            Text("Параметры: ${plan.parameters.entries.joinToString(", ") { "${it.key}=${it.value}" }}",
                style = MaterialTheme.typography.bodySmall)
            Text(if (plan.downscaled)
                "Перед выполнением фото будет уменьшено до ${plan.workingSize.joinToString("×")} пикселей из-за лимита MCP. Результат будет этого рабочего разрешения."
                else "Рабочее разрешение: ${plan.workingSize.joinToString("×")}. План действует 5 минут.",
                style = MaterialTheme.typography.bodySmall)
            Button(onClick = onExecute, enabled = !busy, modifier = Modifier.fillMaxWidth()) {
                Text(if (busy) "Выполняется MCP..." else "Подтвердить и обработать через MCP")
            }
        }
        if (busy) OutlinedButton(onClick = onCancel) { Text("Отменить запрос агента") }
    }
}

package com.example.pc_vision.ui.screens

import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.example.pc_vision.ai.AiChatTurn
import com.example.pc_vision.network.AiStatusDto
import com.example.pc_vision.network.AiAgentPlanDto
import com.example.pc_vision.network.AiWorkflowPlanDto
import com.example.pc_vision.network.AiWorkflowLogEntry
import com.example.pc_vision.network.NeuralStatusDto

/** S14 is image question answering only. S15 will add MCP tool execution. */
@Composable
internal fun S14AiChatScreen(
    neuralStatus: NeuralStatusDto? = null, neuralBusy: Boolean = false,
    neuralNotice: String = "", onNeuralRefresh: () -> Unit = {},
    onNeuralRun: (String, Map<String, String>) -> Unit = { _, _ -> },
    onNeuralCancel: () -> Unit = {},
    photo: Bitmap?, photoB: Bitmap?, hasImage: Boolean, hasSecondImage: Boolean,
    onPickBGallery: () -> Unit, onPickBAsset: () -> Unit, onClearB: () -> Unit,
    turns: List<AiChatTurn>, busy: Boolean,
    status: AiStatusDto?, notice: String,
    onSend: (String) -> Unit, onClear: () -> Unit, onCancel: () -> Unit,
    onRefresh: () -> Unit, onBack: () -> Unit,
    agentPlan: AiAgentPlanDto? = null, agentBusy: Boolean = false, agentNotice: String = "",
    onAgentPropose: (String) -> Unit = {}, onAgentExecute: () -> Unit = {},
    onAgentCancel: () -> Unit = {},
    workflowPlan: AiWorkflowPlanDto? = null, workflowBusy: Boolean = false,
    workflowNotice: String = "", workflowLogs: List<AiWorkflowLogEntry> = emptyList(),
    workflowPrevious: Bitmap? = null, workflowPreview: Bitmap? = null,
    onWorkflowPropose: (String) -> Unit = {}, onWorkflowNext: () -> Unit = {},
    onWorkflowCancel: () -> Unit = {}, onWorkflowOpenResult: () -> Unit = {}
) {
    var prompt by remember { mutableStateOf("") }
    val listState = rememberLazyListState()
    LaunchedEffect(turns.size) {
        if (turns.isNotEmpty()) listState.animateScrollToItem(turns.size - 1)
    }
    Column(
        modifier = Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding()
            .padding(horizontal = 18.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick = onBack) { Text("Назад") }
            Text("AI-ассистент", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
        }
        Text("S14: консультация. S15: один метод через MCP. S16: цепочка из 2–3 методов с оценкой результата.",
            style = MaterialTheme.typography.bodySmall)
        if (photo != null) {
            Image(bitmap = photo.asImageBitmap(), contentDescription = "Фото A для AI-анализа",
                modifier = Modifier.fillMaxWidth().height(140.dp), contentScale = ContentScale.Fit)
        } else if (!hasImage) {
            Text("Фотография не выбрана. Вернитесь на главный экран и выберите фото A.",
                color = MaterialTheme.colorScheme.error)
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick = onPickBGallery, enabled = !busy && !agentBusy && !workflowBusy,
                modifier = Modifier.weight(1f)) { Text("B: галерея") }
            OutlinedButton(onClick = onPickBAsset, enabled = !busy && !agentBusy && !workflowBusy,
                modifier = Modifier.weight(1f)) { Text("B: спрайты") }
        }
        if (hasSecondImage) OutlinedButton(onClick = onClearB, enabled = !busy && !agentBusy && !workflowBusy) { Text("Убрать фото B") }
        if (hasSecondImage) {
            Text("Фото B будет отправлено вместе с A для сравнения.",
                style = MaterialTheme.typography.bodySmall)
            if (photoB != null) {
                Image(bitmap = photoB.asImageBitmap(), contentDescription = "Фото B для сравнения",
                    modifier = Modifier.fillMaxWidth().height(100.dp), contentScale = ContentScale.Fit)
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(
                text = if (status?.available == true) "Готово: ${status.model}" else "Модель не подключена",
                modifier = Modifier.weight(1f), style = MaterialTheme.typography.bodySmall
            )
            OutlinedButton(onClick = onRefresh) { Text("Проверить") }
        }
        Text(notice, style = MaterialTheme.typography.bodySmall,
            color = if (notice.startsWith("Не удалось") || notice.startsWith("Ollama")) MaterialTheme.colorScheme.error
            else MaterialTheme.colorScheme.onSurfaceVariant)
        LazyColumn(
            state = listState,
            modifier = Modifier.weight(1f).fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(10.dp),
            contentPadding = PaddingValues(vertical = 8.dp)
        ) {
            item {
                S17NeuralPanel(hasImage, neuralStatus, neuralBusy, neuralNotice,
                    onNeuralRefresh, onNeuralRun, onNeuralCancel)
                Spacer(Modifier.height(16.dp))
                S15AgentPanel(hasImage, agentPlan, agentBusy || busy || workflowBusy, agentNotice,
                    onAgentPropose, onAgentExecute, onAgentCancel)
                Spacer(Modifier.height(12.dp))
                S16WorkflowPanel(hasImage, workflowPlan, workflowBusy || busy || agentBusy,
                    workflowNotice, workflowLogs, workflowPrevious, workflowPreview,
                    onWorkflowPropose, onWorkflowNext, onWorkflowCancel, onWorkflowOpenResult)
            }
            if (turns.isEmpty()) item {
                Text("Пример: «Опиши изображение. Какие дефекты качества заметны? Какие методы PC Vision стоит попробовать?»",
                    style = MaterialTheme.typography.bodyMedium)
            }
            items(turns) { turn ->
                val user = turn.role == "user"
                Column(modifier = Modifier.fillMaxWidth().background(
                    if (user) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceVariant,
                    RoundedCornerShape(14.dp)
                ).padding(12.dp)) {
                    Text(if (user) "Вы" else "Qwen3-VL · ответ модели",
                        style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.Bold)
                    Spacer(Modifier.height(4.dp))
                    Text(turn.content)
                }
            }
        }
        OutlinedTextField(
            value = prompt,
            onValueChange = { if (it.length <= 2500) prompt = it },
            modifier = Modifier.fillMaxWidth(),
            label = { Text("Вопрос о фотографии") },
            minLines = 2, maxLines = 4, enabled = !busy && !agentBusy && !workflowBusy
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = { onSend(prompt); prompt = "" },
                enabled = hasImage && !busy && !agentBusy && !workflowBusy && prompt.isNotBlank(), modifier = Modifier.weight(1f)) {
                Text(if (busy) "Анализ..." else "Отправить")
            }
            if (busy) {
                OutlinedButton(onClick = onCancel) { Text("Отмена") }
            } else {
                FilledTonalButton(onClick = onClear, enabled = turns.isNotEmpty()) { Text("Очистить") }
            }
        }
    }
}

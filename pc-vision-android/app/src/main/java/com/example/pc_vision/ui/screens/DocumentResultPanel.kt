package com.example.pc_vision.ui.screens

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.example.pc_vision.network.DocumentResult
import com.example.pc_vision.network.DocumentCorner
import com.example.pc_vision.network.OcrResult

@Composable
internal fun DocumentResultPanel(
    result: DocumentResult,
    onUseCorners: ((List<DocumentCorner>) -> Unit)?
) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(13.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text("Геометрия документа", style = MaterialTheme.typography.titleMedium)
            if (result.cornersPercent.size == 4) {
                Text("Лист занимает ≈${result.coveragePercent}% исходного кадра. " +
                    "Координаты углов сохранены относительно оригинала.",
                    style = MaterialTheme.typography.bodySmall)
                if (onUseCorners != null) {
                    Button(onClick = { onUseCorners(result.cornersPercent) },
                        modifier = Modifier.fillMaxWidth()) {
                        Text("Сканировать по найденным углам")
                    }
                }
            }
            result.deskewCorrectionDegrees?.let {
                Text("Коррекция наклона: $it°", style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}

/** OCR text is displayed as ordinary plain text, never as HTML or executable markup. */
@Composable
internal fun OcrResultPanel(ocr: OcrResult) {
    val context = LocalContext.current
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(13.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Распознанный текст", style = MaterialTheme.typography.titleMedium)
            Text("Слов: ${ocr.wordCount} · средняя уверенность: ${ocr.meanConfidence}% · язык: ${ocr.language}",
                style = MaterialTheme.typography.bodySmall)
            Text("Уверенность OCR не гарантирует правильность распознавания.",
                style = MaterialTheme.typography.bodySmall)
            if (ocr.text.isBlank()) {
                Text("Текст не обнаружен. Попробуйте повысить контраст, выбрать другой язык или снизить порог.")
            } else {
                SelectionContainer {
                    Text(ocr.text, modifier = Modifier.fillMaxWidth().heightIn(max = 210.dp)
                        .verticalScroll(rememberScrollState()), style = MaterialTheme.typography.bodyMedium)
                }
                Button(onClick = {
                    val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                    clipboard.setPrimaryClip(ClipData.newPlainText("PC Vision OCR", ocr.text))
                }, modifier = Modifier.fillMaxWidth()) { Text("Копировать текст") }
            }
        }
    }
}

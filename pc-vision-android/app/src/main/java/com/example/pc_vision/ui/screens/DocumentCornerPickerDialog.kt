package com.example.pc_vision.ui.screens

import android.graphics.Bitmap
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog

/** S09: four ordered corners in original-image percentage coordinates. */
@Composable
internal fun DocumentCornerPickerDialog(
    bitmap: Bitmap,
    onDismiss: () -> Unit,
    onPick: (List<ImagePercentPoint>) -> Unit
) {
    val corners = remember(bitmap) { mutableStateListOf<ImagePercentPoint>() }
    var viewSize by remember { mutableStateOf(IntSize.Zero) }
    val names = listOf("верхний левый", "верхний правый", "нижний правый", "нижний левый")
    val valid = corners.size == 4 && validDocumentCornerPolygon(corners.flatMap { listOf(it.x, it.y) })
    Dialog(onDismissRequest = onDismiss) {
        Surface(shape = RoundedCornerShape(22.dp), color = MaterialTheme.colorScheme.surface) {
            Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(9.dp)) {
                Text("Углы бумажного листа", style = MaterialTheme.typography.titleMedium)
                Text("Нажимайте по порядку: верхний левый → верхний правый → нижний правый → нижний левый. " +
                    "Касания на полях предпросмотра игнорируются.", style = MaterialTheme.typography.bodySmall)
                Box(
                    modifier = Modifier.fillMaxWidth().height(310.dp)
                        .clip(RoundedCornerShape(10.dp))
                        .background(MaterialTheme.colorScheme.surfaceVariant)
                        .onSizeChanged { viewSize = it }
                        .pointerInput(bitmap, viewSize) {
                            detectTapGestures { tap ->
                                val p = imagePointFromTouch(
                                    tap.x, tap.y, viewSize.width.toFloat(), viewSize.height.toFloat(),
                                    bitmap.width, bitmap.height
                                ) ?: return@detectTapGestures
                                if (corners.size == 4) corners.clear()
                                corners.add(p)
                            }
                        },
                    contentAlignment = Alignment.Center
                ) {
                    Image(
                        bitmap = bitmap.asImageBitmap(), contentDescription = "Укажите четыре угла документа",
                        contentScale = ContentScale.Fit, modifier = Modifier.fillMaxSize()
                    )
                    Canvas(modifier = Modifier.fillMaxSize()) {
                        val dots = corners.map { point ->
                            val mapped = imagePointToView(point, size.width, size.height, bitmap.width, bitmap.height)
                            Offset(mapped.first, mapped.second)
                        }
                        dots.forEach { dot ->
                            drawCircle(Color.Yellow, radius = 6.dp.toPx(), center = dot)
                            drawCircle(Color.Black, radius = 2.dp.toPx(), center = dot)
                        }
                        for (i in 1 until dots.size) {
                            drawLine(Color.Yellow, dots[i - 1], dots[i], strokeWidth = 2.dp.toPx())
                        }
                        if (dots.size == 4) {
                            drawLine(Color.Yellow, dots[3], dots[0], strokeWidth = 2.dp.toPx())
                        }
                    }
                }
                Text(
                    if (corners.size < 4) "Следующая точка: ${names[corners.size]} (${corners.size}/4)"
                    else if (valid) "Лист выделен. Можно применить коррекцию."
                    else "Контур неверен: выберите четыре непересекающихся угла по часовой стрелке.",
                    style = MaterialTheme.typography.bodySmall,
                    color = if (corners.size == 4 && !valid) MaterialTheme.colorScheme.error
                            else MaterialTheme.colorScheme.onSurface
                )
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    TextButton(onClick = onDismiss) { Text("Отмена") }
                    TextButton(onClick = { if (corners.isNotEmpty()) corners.removeAt(corners.lastIndex) },
                        enabled = corners.isNotEmpty()) { Text("Назад") }
                    Button(onClick = { onPick(corners.toList()) }, enabled = valid,
                        modifier = Modifier.weight(1f)) { Text("Применить") }
                }
            }
        }
    }
}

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
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog

/** Point: one tap. Rectangle: two opposite corner taps. Image fits with letterboxing. */
@Composable
internal fun SegmentationGeometryPickerDialog(
    bitmap: Bitmap,
    rectangle: Boolean,
    onDismiss: () -> Unit,
    onPick: (ImagePercentPoint, ImagePercentPoint?) -> Unit,
    title: String? = null,
    instructions: String? = null,
    pointError: ((ImagePercentPoint) -> String?)? = null
) {
    var viewSize by remember { mutableStateOf(IntSize.Zero) }
    var start by remember(bitmap, rectangle) { mutableStateOf<ImagePercentPoint?>(null) }
    var end by remember(bitmap, rectangle) { mutableStateOf<ImagePercentPoint?>(null) }
    val pointValidationError = start?.let { pointError?.invoke(it) }
    val validRect = !rectangle || (start != null && end != null &&
        kotlin.math.abs(start!!.x - end!!.x) >= 2f &&
        kotlin.math.abs(start!!.y - end!!.y) >= 2f)

    Dialog(onDismissRequest = onDismiss) {
        Surface(shape = RoundedCornerShape(24.dp), color = MaterialTheme.colorScheme.surface) {
            Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(title ?: if (rectangle) "Выделите объект" else "Выберите опорную точку",
                     style = MaterialTheme.typography.titleMedium)
                Text(instructions ?: if (rectangle)
                    "Нажмите два противоположных угла прямоугольника. Весь объект должен быть внутри. " +
                    "Третье нажатие начнёт выбор заново."
                    else "Нажмите внутри нужной области. Отступы вокруг фотографии не выбираются.",
                    style = MaterialTheme.typography.bodySmall)
                Box(modifier = Modifier.fillMaxWidth().height(340.dp)
                    .clip(RoundedCornerShape(12.dp)).background(MaterialTheme.colorScheme.surfaceVariant)
                    .onSizeChanged { viewSize = it }
                    .pointerInput(bitmap, rectangle, viewSize, start, end) {
                        detectTapGestures { touch ->
                            val point = imagePointFromTouch(touch.x, touch.y,
                                viewSize.width.toFloat(), viewSize.height.toFloat(),
                                bitmap.width, bitmap.height) ?: return@detectTapGestures
                            if (!rectangle || start == null || end != null) {
                                start = point
                                end = null
                            } else end = point
                        }
                    }, contentAlignment = Alignment.Center) {
                    Image(bitmap = bitmap.asImageBitmap(), contentDescription = "Выбор области сегментации",
                        modifier = Modifier.fillMaxSize(), contentScale = ContentScale.Fit)
                    Canvas(modifier = Modifier.fillMaxSize()) {
                        val first = start ?: return@Canvas
                        val a = imagePointToView(first, size.width, size.height,
                            bitmap.width, bitmap.height)
                        drawCircle(Color.Yellow, radius = 6.dp.toPx(), center = Offset(a.first, a.second))
                        val last = end
                        if (rectangle && last != null) {
                            val b = imagePointToView(last, size.width, size.height,
                                bitmap.width, bitmap.height)
                            drawRect(Color.Yellow,
                                topLeft = Offset(minOf(a.first,b.first), minOf(a.second,b.second)),
                                size = Size(kotlin.math.abs(a.first-b.first), kotlin.math.abs(a.second-b.second)),
                                style = Stroke(width = 2.dp.toPx()))
                        }
                    }
                }
                if (start != null) {
                    Text(if (rectangle && end != null)
                        "Область выбрана в процентах от оригинала"
                        else if (rectangle) "Выберите второй угол" else "Точка выбрана",
                        style = MaterialTheme.typography.labelMedium)
                }
                if (pointValidationError != null) {
                    Text(pointValidationError, color = MaterialTheme.colorScheme.error,
                         style = MaterialTheme.typography.bodySmall)
                }
                if (rectangle && end != null && !validRect) {
                    Text("Область слишком мала: каждая сторона должна быть не меньше 2%.",
                        color = MaterialTheme.colorScheme.error,
                        style = MaterialTheme.typography.bodySmall)
                }
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    TextButton(onClick = onDismiss) { Text("Отмена") }
                    Button(onClick = { start?.let { onPick(it, end) } },
                        enabled = start != null && pointValidationError == null && validRect && (!rectangle || end != null),
                        modifier = Modifier.weight(1f)) {
                        Text("Использовать выбор")
                    }
                }
            }
        }
    }
}

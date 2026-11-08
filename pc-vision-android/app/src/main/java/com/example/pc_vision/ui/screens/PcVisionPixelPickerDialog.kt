package com.example.pc_vision.ui.screens

import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog

/** Пипетка для выбранного изображения. */
@Composable
internal fun PixelPickerDialog(
    bitmap: Bitmap,
    onDismiss: () -> Unit,
    onPickColor: (String) -> Unit,
    sampleRadius: Int = 0
) {
    var containerSize by remember { mutableStateOf(IntSize.Zero) }
    var selectedHex by remember { mutableStateOf<String?>(null) }

    Dialog(onDismissRequest = onDismiss) {
        Surface(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(32.dp),
            color = CardWhite,
            shadowElevation = 20.dp
        ) {
            Column(modifier = Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = "Выбор опорного цвета",
                            color = TextPrimary,
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            text = if (sampleRadius > 0)
                                "Нажмите на серый или белый участок: берётся медиана области 5×5 пикселей"
                                else "Нажмите на пиксель оригинального изображения",
                            color = TextSecondary,
                            style = MaterialTheme.typography.bodySmall
                        )
                    }
                    Text(text = "Закрыть", color = Accent, fontWeight = FontWeight.Bold, modifier = Modifier.clickable { onDismiss() })
                }

                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(360.dp)
                        .clip(RoundedCornerShape(24.dp))
                        .background(SoftGray)
                        .onSizeChanged { containerSize = it }
                        .pointerInput(bitmap, containerSize) {
                            detectTapGestures { offset ->
                                val hex = pickHexFromBitmap(bitmap, offset, containerSize, sampleRadius)
                                if (hex != null) selectedHex = hex
                            }
                        },
                    contentAlignment = Alignment.Center
                ) {
                    Image(
                        bitmap = bitmap.asImageBitmap(),
                        contentDescription = "Original image for pixel picking",
                        modifier = Modifier.fillMaxSize(),
                        contentScale = ContentScale.Fit
                    )
                }

                selectedHex?.let { hex ->
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Box(
                            modifier = Modifier
                                .size(42.dp)
                                .clip(CircleShape)
                                .background(parseComposeColor(hex))
                        )
                        Spacer(modifier = Modifier.width(12.dp))
                        Text(text = "Выбран цвет: $hex", color = TextPrimary, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                    }
                }

                Button(
                    onClick = { selectedHex?.let { onPickColor(it) } },
                    enabled = selectedHex != null,
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(54.dp),
                    shape = RoundedCornerShape(18.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = Accent, contentColor = Color.White)
                ) {
                    Text(text = "Использовать этот цвет", fontWeight = FontWeight.Bold)
                }
            }
        }
    }
}


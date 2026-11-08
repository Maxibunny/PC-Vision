package com.example.pc_vision.ui.screens

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Slider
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
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import kotlin.math.roundToInt

/** Интерактивный HSV/alpha-редактор цвета. */
@Composable
internal fun BlenderColorPickerDialog(
    title: String,
    initialHex: String,
    onDismiss: () -> Unit,
    onSelect: (String) -> Unit
) {
    val initialColorState = remember(initialHex) { parseInitialColorState(initialHex) }

    var hue by remember(initialHex) { mutableStateOf(initialColorState.hue) }
    var saturation by remember(initialHex) { mutableStateOf(initialColorState.saturation) }
    var value by remember(initialHex) { mutableStateOf(initialColorState.value) }
    var alpha by remember(initialHex) { mutableStateOf(initialColorState.alpha) }

    var brightness by remember(initialHex) { mutableStateOf(0f) }
    var contrast by remember(initialHex) { mutableStateOf(0f) }
    var saturationBoost by remember(initialHex) { mutableStateOf(0f) }

    var currentHex by remember(initialHex) {
        mutableStateOf(adjustedHsvToHex(hue, saturation, value, alpha, brightness, contrast, saturationBoost))
    }

    var svSize by remember { mutableStateOf(IntSize.Zero) }
    var hueSize by remember { mutableStateOf(IntSize.Zero) }

    fun refreshHex() {
        currentHex = adjustedHsvToHex(hue, saturation, value, alpha, brightness, contrast, saturationBoost)
    }

    fun updateSvFromOffset(offset: Offset) {
        if (svSize.width <= 0 || svSize.height <= 0) return
        saturation = (offset.x / svSize.width.toFloat()).coerceIn(0f, 1f)
        value = (1f - offset.y / svSize.height.toFloat()).coerceIn(0f, 1f)
        refreshHex()
    }

    fun updateHueFromOffset(offset: Offset) {
        if (hueSize.width <= 0) return
        hue = (offset.x / hueSize.width.toFloat() * 360f).coerceIn(0f, 360f)
        refreshHex()
    }

    val svBitmap = remember(hue, svSize) {
        if (svSize.width > 0 && svSize.height > 0) {
            createSaturationValueBitmap(svSize.width, svSize.height, hue)
        } else null
    }

    val hueBitmap = remember(hueSize) {
        if (hueSize.width > 0 && hueSize.height > 0) {
            createHueSliderBitmap(hueSize.width, hueSize.height)
        } else null
    }

    Dialog(onDismissRequest = onDismiss) {
        Surface(
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(max = 760.dp)
                .navigationBarsPadding()
                .statusBarsPadding(),
            shape = RoundedCornerShape(32.dp),
            color = CardWhite,
            shadowElevation = 20.dp
        ) {
            Column(
                modifier = Modifier
                    .padding(18.dp)
                    .verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(text = title, color = TextPrimary, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        Text(text = "Blender-like color editor", color = TextSecondary, style = MaterialTheme.typography.bodySmall)
                    }
                    Text(text = "Закрыть", color = Accent, fontWeight = FontWeight.Bold, modifier = Modifier.clickable { onDismiss() })
                }

                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(230.dp)
                        .clip(RoundedCornerShape(22.dp))
                        .background(SoftGray)
                        .onSizeChanged { svSize = it }
                        .pointerInput(hue, svSize) { detectTapGestures { offset -> updateSvFromOffset(offset) } }
                        .pointerInput(hue, svSize) {
                            detectDragGestures(
                                onDragStart = { offset -> updateSvFromOffset(offset) },
                                onDrag = { change, _ -> updateSvFromOffset(change.position) }
                            )
                        },
                    contentAlignment = Alignment.Center
                ) {
                    if (svBitmap != null) {
                        Image(
                            bitmap = svBitmap.asImageBitmap(),
                            contentDescription = "Saturation value square",
                            modifier = Modifier.fillMaxSize(),
                            contentScale = ContentScale.FillBounds
                        )
                    }

                    if (svSize.width > 0 && svSize.height > 0) {
                        Box(
                            modifier = Modifier
                                .align(Alignment.TopStart)
                                .offset {
                                    IntOffset(
                                        x = (saturation * svSize.width - 9f).roundToInt(),
                                        y = ((1f - value) * svSize.height - 9f).roundToInt()
                                    )
                                }
                                .size(18.dp)
                                .clip(CircleShape)
                                .background(Color.White)
                                .padding(3.dp)
                        ) {
                            Box(
                                modifier = Modifier
                                    .fillMaxSize()
                                    .clip(CircleShape)
                                    .background(parseComposeColor(currentHex))
                            )
                        }
                    }
                }

                Column(verticalArrangement = Arrangement.spacedBy(7.dp)) {
                    Text(text = "Hue", color = TextPrimary, fontWeight = FontWeight.Bold)
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(28.dp)
                            .clip(RoundedCornerShape(14.dp))
                            .background(SoftGray)
                            .onSizeChanged { hueSize = it }
                            .pointerInput(hueSize) { detectTapGestures { offset -> updateHueFromOffset(offset) } }
                            .pointerInput(hueSize) {
                                detectDragGestures(
                                    onDragStart = { offset -> updateHueFromOffset(offset) },
                                    onDrag = { change, _ -> updateHueFromOffset(change.position) }
                                )
                            }
                    ) {
                        if (hueBitmap != null) {
                            Image(
                                bitmap = hueBitmap.asImageBitmap(),
                                contentDescription = "Hue slider",
                                modifier = Modifier.fillMaxSize(),
                                contentScale = ContentScale.FillBounds
                            )
                        }
                        if (hueSize.width > 0) {
                            Box(
                                modifier = Modifier
                                    .align(Alignment.TopStart)
                                    .offset { IntOffset(x = (hue / 360f * hueSize.width - 4f).roundToInt(), y = 0) }
                                    .width(8.dp)
                                    .height(28.dp)
                                    .clip(RoundedCornerShape(4.dp))
                                    .background(Color.White)
                            )
                        }
                    }
                }

                BlenderSlider("Alpha / прозрачность", alpha, 0f..1f, "${(alpha * 100).roundToInt()}%") {
                    alpha = it
                    refreshHex()
                }
                BlenderSlider("Brightness / яркость", brightness, -1f..1f, String.format("%.2f", brightness)) {
                    brightness = it
                    refreshHex()
                }
                BlenderSlider("Contrast / контраст", contrast, -1f..1f, String.format("%.2f", contrast)) {
                    contrast = it
                    refreshHex()
                }
                BlenderSlider("Saturation / насыщенность", saturationBoost, -1f..1f, String.format("%.2f", saturationBoost)) {
                    saturationBoost = it
                    refreshHex()
                }

                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(
                        modifier = Modifier
                            .size(54.dp)
                            .clip(CircleShape)
                            .background(parseComposeColor(currentHex))
                    )
                    Spacer(modifier = Modifier.width(12.dp))
                    OutlinedTextField(
                        value = currentHex,
                        onValueChange = { newHex ->
                            currentHex = newHex
                            if (isValidHexColorWithAlpha(newHex)) {
                                val parsed = parseInitialColorState(newHex)
                                hue = parsed.hue
                                saturation = parsed.saturation
                                value = parsed.value
                                alpha = parsed.alpha
                            }
                        },
                        modifier = Modifier.weight(1f),
                        label = { Text("#RRGGBB или #AARRGGBB") },
                        singleLine = true,
                        shape = RoundedCornerShape(16.dp)
                    )
                }

                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    FilledTonalButton(
                        onClick = {
                            brightness = 0f
                            contrast = 0f
                            saturationBoost = 0f
                            alpha = 1f
                            refreshHex()
                        },
                        modifier = Modifier
                            .weight(1f)
                            .height(52.dp),
                        shape = RoundedCornerShape(18.dp),
                        colors = ButtonDefaults.filledTonalButtonColors(containerColor = SoftGray, contentColor = TextPrimary)
                    ) {
                        Text(text = "Сброс", fontWeight = FontWeight.Bold)
                    }

                    Button(
                        onClick = {
                            val finalHex = normalizeHexWithAlpha(currentHex)
                            onSelect(normalizeHex(finalHex))
                        },
                        enabled = isValidHexColorWithAlpha(currentHex),
                        modifier = Modifier
                            .weight(1f)
                            .height(52.dp),
                        shape = RoundedCornerShape(18.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = Accent,
                            contentColor = Color.White,
                            disabledContainerColor = SoftBorder,
                            disabledContentColor = TextSecondary
                        )
                    ) {
                        Text(text = "Сохранить цвет", fontWeight = FontWeight.Bold)
                    }
                }

                Text(
                    text = "Важно: backend сейчас использует только RGB. Alpha сохраняется в редакторе, но при обработке изображения прозрачность не применяется.",
                    color = TextSecondary,
                    style = MaterialTheme.typography.bodySmall
                )
            }
        }
    }
}

@Composable
private fun BlenderSlider(
    title: String,
    value: Float,
    valueRange: ClosedFloatingPointRange<Float>,
    valueText: String,
    onValueChange: (Float) -> Unit
) {
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                text = title,
                color = TextPrimary,
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.weight(1f)
            )
            Text(text = valueText, color = TextSecondary, style = MaterialTheme.typography.bodySmall)
        }
        Slider(value = value, onValueChange = onValueChange, valueRange = valueRange)
    }
}


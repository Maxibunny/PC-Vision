package com.example.pc_vision.ui.screens

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.FilterChip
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.unit.dp
import com.example.pc_vision.network.ImageAnalysis
import java.util.Locale

/** S07: компактная карточка диагностики, не вытесняющая просмотр фото с экрана. */
@Composable
internal fun ImageAnalyticsPanel(analysis: ImageAnalysis) {
    var expanded by remember(analysis) { mutableStateOf(false) }
    var showRgb by remember(analysis) { mutableStateOf(true) }

    Column(
        modifier = Modifier.fillMaxWidth()
            .background(MaterialTheme.colorScheme.surfaceVariant, RoundedCornerShape(16.dp))
            .padding(horizontal = 12.dp, vertical = 6.dp)
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.weight(1f)) {
                Text("Аналитика изображения", style = MaterialTheme.typography.titleSmall)
                Text("${analysis.width} × ${analysis.height} · ${analysis.sampledPixels} пикс. в выборке",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            TextButton(onClick = { expanded = !expanded }) {
                Text(if (expanded) "Свернуть" else "График и метрики")
            }
        }
        if (expanded) {
            Column(modifier = Modifier.fillMaxWidth().heightIn(max = 248.dp)
                .verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("Яркость: ${metric(analysis.brightnessMean)}/255 · контраст σ: ${metric(analysis.contrastStd)}",
                    style = MaterialTheme.typography.bodySmall)
                Text("Резкость (Var Laplacian): ${metric(analysis.sharpnessLaplacianVariance)}",
                    style = MaterialTheme.typography.bodySmall)
                Text("Высокочастотные отклонения (MAD): ${metric(analysis.noiseMadProxy)}",
                    style = MaterialTheme.typography.bodySmall)
                Text("Чёрные 0: ${metric(analysis.clippedBlackPct)}% · белые 255: ${metric(analysis.clippedWhitePct)}%",
                    style = MaterialTheme.typography.bodySmall)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(selected = showRgb, onClick = { showRgb = true }, label = { Text("RGB") })
                    FilterChip(selected = !showRgb, onClick = { showRgb = false }, label = { Text("Серый") })
                }
                HistogramCanvas(analysis, showRgb = showRgb)
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("0", style = MaterialTheme.typography.labelSmall)
                    Text("128", style = MaterialTheme.typography.labelSmall)
                    Text("255", style = MaterialTheme.typography.labelSmall)
                }
                Text("Доминирующие цвета (приближённо, ячейки RGB 32 уровня):",
                    style = MaterialTheme.typography.labelSmall)
                Row(modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    analysis.dominantColors.forEach { entry ->
                        val swatch = runCatching { Color(android.graphics.Color.parseColor(entry.hex)) }
                            .getOrElse { Color.Gray }
                        Row(verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                            Box(Modifier.size(16.dp).background(swatch, RoundedCornerShape(3.dp)))
                            Text("${entry.hex} · ${metric(entry.percent)}%", style = MaterialTheme.typography.labelSmall)
                        }
                    }
                }
                Text("Резкость и MAD — относительные показатели; значение зависит от масштаба, текстуры и условий съёмки.",
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    style = MaterialTheme.typography.labelSmall)
            }
        }
    }
}

@Composable
private fun HistogramCanvas(analysis: ImageAnalysis, showRgb: Boolean) {
    val histograms = analysis.histograms
    val graphs = if (showRgb) {
        listOf(histograms.red to Color(0xFFDC4444),
            histograms.green to Color(0xFF20A568),
            histograms.blue to Color(0xFF3586D4))
    } else listOf(histograms.gray to Color(0xFF555C68))
    Canvas(modifier = Modifier.fillMaxWidth().height(100.dp)) {
        val peak = graphs.flatMap { it.first }.maxOrNull()?.takeIf { it > 0 }?.toFloat() ?: 1f
        graphs.forEach { (bins, color) ->
            if (bins.size >= 2) {
                val path = Path()
                bins.forEachIndexed { index, count ->
                    val x = size.width * index / (bins.size - 1)
                    val y = size.height * (1f - count.toFloat() / peak)
                    if (index == 0) path.moveTo(x, y) else path.lineTo(x, y)
                }
                drawPath(path = path, color = color, style = Stroke(width = 1.8.dp.toPx()))
            }
        }
    }
}

private fun metric(value: Double): String = String.format(Locale.US, "%.2f", value)

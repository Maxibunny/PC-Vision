package com.example.pc_vision.ui.screens

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.example.pc_vision.network.ComparisonMetrics
import java.util.Locale

@Composable
internal fun ComparisonMetricsPanel(metrics: ComparisonMetrics) {
    ElevatedCard(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text("Сравнение A и B", style = MaterialTheme.typography.titleSmall)
            Text("MSE: ${String.format(Locale.US, "%.3f", metrics.mse)} · " +
                 "MAE: ${String.format(Locale.US, "%.3f", metrics.mae)}")
            Text("PSNR: ${metrics.psnrDb?.let { String.format(Locale.US, "%.2f dB", it) } ?: "∞ (совпадение)"} · " +
                 "SSIM: ${String.format(Locale.US, "%.4f", metrics.ssim)}")
            Text("${metrics.width} × ${metrics.height} · ${metrics.comparedPixels} пикселей",
                style = MaterialTheme.typography.bodySmall)
            Text("Чем ниже MSE, тем ближе к эталону B; MSE/SSIM не измеряют художественное качество.",
                style = MaterialTheme.typography.bodySmall, color = TextSecondary)
        }
    }
}

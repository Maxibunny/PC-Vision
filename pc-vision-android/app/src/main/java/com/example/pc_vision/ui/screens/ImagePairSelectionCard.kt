package com.example.pc_vision.ui.screens

import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.dp

/** S08: two independent inputs; B is never confused with the selected source A. */
@Composable
internal fun ImagePairSelectionCard(
    firstBitmap: Bitmap?,
    secondBitmap: Bitmap?,
    secondSelected: Boolean,
    secondImageSource: String?,
    enabled: Boolean,
    onPickSecondGallery: () -> Unit,
    onPickSecondAsset: () -> Unit,
    onClearSecond: () -> Unit
) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("Две фотографии", style = MaterialTheme.typography.titleMedium)
            Text("A — основная фотография, B — вторая. Совпадения показываются A | B; " +
                "гомография преобразует B в систему координат A.",
                style = MaterialTheme.typography.bodySmall)
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Column(modifier = Modifier.weight(1f)) {
                    Text("Фото A", style = MaterialTheme.typography.labelMedium)
                    if (firstBitmap != null) {
                        Image(bitmap = firstBitmap.asImageBitmap(), contentDescription = "Фотография A",
                            contentScale = ContentScale.Fit,
                            modifier = Modifier.fillMaxWidth().height(108.dp))
                    } else Text("Не выбрано", style = MaterialTheme.typography.bodySmall)
                }
                Column(modifier = Modifier.weight(1f)) {
                    Text("Фото B", style = MaterialTheme.typography.labelMedium)
                    if (secondBitmap != null) {
                        Image(bitmap = secondBitmap.asImageBitmap(), contentDescription = "Фотография B",
                            contentScale = ContentScale.Fit,
                            modifier = Modifier.fillMaxWidth().height(108.dp))
                    } else Text(if (secondSelected) "Загружается предпросмотр…" else "Не выбрано",
                        style = MaterialTheme.typography.bodySmall)
                }
            }
            Text(if (secondSelected) "Заменить фотографию B" else "Источник фотографии B",
                style = MaterialTheme.typography.labelLarge)
            if (secondSelected && !secondImageSource.isNullOrBlank()) {
                Text("Выбрано: $secondImageSource", style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.primary)
            }
            FilledTonalButton(onClick = onPickSecondGallery, enabled = enabled,
                modifier = Modifier.fillMaxWidth()) {
                Text("Галерея телефона")
            }
            OutlinedButton(onClick = onPickSecondAsset, enabled = enabled,
                modifier = Modifier.fillMaxWidth()) {
                Text("Встроенные изображения (спрайты)")
            }
            if (secondSelected) {
                OutlinedButton(onClick = onClearSecond, enabled = enabled,
                    modifier = Modifier.fillMaxWidth()) { Text("Убрать фото B") }
            }
            Text("Для регистрации нужны перекрывающиеся участки одной плоской сцены " +
                "или снимки с вращением камеры. На произвольной 3D-сцене выравнивание может быть неточным.",
                style = MaterialTheme.typography.bodySmall)
        }
    }
}

package com.example.pc_vision.ui.components

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import com.example.pc_vision.ui.theme.AppAccent
import com.example.pc_vision.ui.theme.AppBackground
import com.example.pc_vision.ui.theme.AppSurface
import com.example.pc_vision.ui.theme.AppTextPrimary
import com.example.pc_vision.ui.theme.AppTextSecondary

/** Only previews are downsampled. Selecting an image returns its original file name. */
private fun decodeAssetThumbnail(context: Context, fileName: String): Bitmap? = runCatching {
    val path = "sprite/$fileName"
    val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    context.assets.open(path).use { BitmapFactory.decodeStream(it, null, bounds) }
    var sampleSize = 1
    while (maxOf(bounds.outWidth, bounds.outHeight) / sampleSize > 320) sampleSize *= 2
    val options = BitmapFactory.Options().apply { inSampleSize = sampleSize }
    context.assets.open(path).use { BitmapFactory.decodeStream(it, null, options) }
}.getOrNull()

/** Shared picker for photo A and photo B. Files come from app/src/main/assets/sprite. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun AssetImagePickerDialog(
    onDismiss: () -> Unit,
    onSelectImage: (String) -> Unit,
    title: String = "Выберите изображение"
) {
    val context = LocalContext.current
    val imageNames = remember(context) {
        runCatching {
            context.assets.list("sprite")
                ?.filter { name -> listOf("png", "jpg", "jpeg", "webp")
                    .contains(name.substringAfterLast('.', "").lowercase()) }
                ?.sortedWith(compareBy<String> { it.substringBeforeLast('.').toIntOrNull() ?: Int.MAX_VALUE }
                    .thenBy { it })
                .orEmpty()
        }.getOrDefault(emptyList())
    }

    Dialog(onDismissRequest = onDismiss) {
        Surface(
            modifier = Modifier.fillMaxWidth().padding(vertical = 12.dp),
            shape = RoundedCornerShape(28.dp),
            color = AppSurface,
            shadowElevation = 18.dp
        ) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(14.dp)
            ) {
                Box(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(end = 72.dp)) {
                        Text(title, color = AppTextPrimary, fontWeight = FontWeight.Bold)
                        Text("Встроенные примеры · assets/sprite", color = AppTextSecondary)
                    }
                    Text(
                        "Закрыть", color = AppAccent, fontWeight = FontWeight.Bold,
                        modifier = Modifier.align(Alignment.TopEnd).clickable(onClick = onDismiss)
                    )
                }
                if (imageNames.isEmpty()) {
                    Box(
                        modifier = Modifier.fillMaxWidth().height(160.dp)
                            .background(AppBackground, RoundedCornerShape(20.dp)),
                        contentAlignment = Alignment.Center
                    ) { Text("Нет встроенных изображений", color = AppTextSecondary) }
                } else {
                    // Scrollable on small emulator screens; avoids an oversized dialog.
                    FlowRow(
                        modifier = Modifier.fillMaxWidth().heightIn(max = 420.dp)
                            .verticalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        imageNames.forEach { fileName ->
                            val preview = remember(context, fileName) {
                                decodeAssetThumbnail(context, fileName)
                            }
                            Column(
                                horizontalAlignment = Alignment.CenterHorizontally,
                                modifier = Modifier.clickable(enabled = preview != null) {
                                    onSelectImage(fileName)
                                    onDismiss()
                                }
                            ) {
                                if (preview != null) {
                                    Image(
                                        bitmap = preview.asImageBitmap(),
                                        contentDescription = "Изображение $fileName",
                                        modifier = Modifier.size(94.dp)
                                            .clip(RoundedCornerShape(16.dp))
                                            .background(AppBackground),
                                        contentScale = ContentScale.Crop
                                    )
                                } else {
                                    Box(modifier = Modifier.size(94.dp).background(AppBackground))
                                }
                                Text(fileName, color = AppTextSecondary)
                            }
                        }
                    }
                }
            }
        }
    }
}

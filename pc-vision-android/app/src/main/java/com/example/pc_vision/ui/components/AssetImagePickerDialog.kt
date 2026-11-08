package com.example.pc_vision.ui.components

import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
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

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun AssetImagePickerDialog(
    onDismiss: () -> Unit,
    onSelectImage: (String) -> Unit
) {
    val context = LocalContext.current

    val imageNames = remember {
        context.assets.list("sprite")
            ?.filter {
                it.endsWith(".png", ignoreCase = true) ||
                        it.endsWith(".jpg", ignoreCase = true) ||
                        it.endsWith(".jpeg", ignoreCase = true) ||
                        it.endsWith(".webp", ignoreCase = true)
            }
            .orEmpty()
    }

    Dialog(onDismissRequest = onDismiss) {
        Surface(
            modifier = Modifier
                .fillMaxWidth()
                .windowInsetsPadding(WindowInsets.safeDrawing),
            shape = RoundedCornerShape(34.dp),
            color = AppSurface,
            shadowElevation = 18.dp
        ) {
            Column(
                modifier = Modifier.padding(18.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                Box(
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column {
                        Text(
                            text = "Выберите изображение",
                            color = AppTextPrimary,
                            fontWeight = FontWeight.Bold
                        )

                        Text(
                            text = "Папка assets/sprite",
                            color = AppTextSecondary
                        )
                    }

                    Text(
                        text = "Закрыть",
                        color = AppAccent,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier
                            .align(Alignment.TopEnd)
                            .clickable { onDismiss() }
                    )
                }

                if (imageNames.isEmpty()) {
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(220.dp)
                            .background(AppBackground, RoundedCornerShape(24.dp)),
                        contentAlignment = Alignment.Center
                    ) {
                        Text(
                            text = "В папке sprite нет изображений",
                            color = AppTextSecondary
                        )
                    }
                } else {
                    FlowRow(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                        verticalArrangement = Arrangement.spacedBy(10.dp),
                        maxItemsInEachRow = 3
                    ) {
                        imageNames.forEach { fileName ->
                            val bitmap = remember(fileName) {
                                context.assets.open("sprite/$fileName").use { input ->
                                    BitmapFactory.decodeStream(input)
                                }
                            }

                            Image(
                                bitmap = bitmap.asImageBitmap(),
                                contentDescription = fileName,
                                modifier = Modifier
                                    .height(96.dp)
                                    .fillMaxWidth(0.3f)
                                    .clip(RoundedCornerShape(18.dp))
                                    .background(AppBackground)
                                    .clickable {
                                        onSelectImage(fileName)
                                        onDismiss()
                                    },
                                contentScale = ContentScale.Crop
                            )
                        }
                    }
                }
            }
        }
    }
}
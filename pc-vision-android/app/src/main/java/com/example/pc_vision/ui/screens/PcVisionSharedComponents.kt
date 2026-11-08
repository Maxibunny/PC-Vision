package com.example.pc_vision.ui.screens

import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import kotlin.math.min

/** Общие карточки, кнопки и индикаторы интерфейса. */
@Composable
internal fun BackendStatusCard(
    isOnline: Boolean,
    text: String,
    onRetry: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(22.dp),
        colors = CardDefaults.cardColors(containerColor = if (isOnline) SoftGreen else ErrorSoft)
    ) {
        Row(modifier = Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(text = "●", color = if (isOnline) Color(0xFF2CAD5B) else ErrorText, fontWeight = FontWeight.Bold)
            Spacer(modifier = Modifier.width(10.dp))
            Text(
                text = text,
                color = if (isOnline) Color(0xFF2CAD5B) else ErrorText,
                style = MaterialTheme.typography.bodySmall,
                modifier = Modifier.weight(1f)
            )
            Text(
                text = "Проверить",
                color = if (isOnline) Color(0xFF2CAD5B) else ErrorText,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.clickable { onRetry() }
            )
        }
    }
}

@Composable
internal fun ColorPreview(hex: String, label: String) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Box(
            modifier = Modifier
                .size(28.dp)
                .clip(CircleShape)
                .background(parseComposeColor(hex))
        )
        Spacer(modifier = Modifier.width(8.dp))
        Text(text = label, color = TextSecondary, style = MaterialTheme.typography.bodySmall)
    }
}

@Composable
internal fun ToggleButton(
    text: String,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    Surface(
        modifier = modifier
            .height(46.dp)
            .clickable { onClick() },
        shape = RoundedCornerShape(16.dp),
        color = if (selected) Accent else CardWhite
    ) {
        Box(contentAlignment = Alignment.Center) {
            Text(
                text = text,
                color = if (selected) Color.White else TextPrimary,
                fontWeight = FontWeight.Bold,
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(horizontal = 8.dp)
            )
        }
    }
}

@Composable
internal fun TopHeader() {
    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End, verticalAlignment = Alignment.CenterVertically) {
        ProPill()
        Spacer(modifier = Modifier.width(10.dp))
        RoundSmallButton(text = "⚙")
    }
}

@Composable
private fun ProPill() {
    Surface(color = SoftOrange, shape = RoundedCornerShape(18.dp)) {
        Text(
            text = "♕ Pro",
            color = Color(0xFFFF8A00),
            style = MaterialTheme.typography.labelMedium,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp)
        )
    }
}

@Composable
private fun RoundSmallButton(text: String) {
    Surface(color = CardWhite, shape = CircleShape, shadowElevation = 8.dp) {
        Box(modifier = Modifier.size(38.dp), contentAlignment = Alignment.Center) {
            Text(text = text, color = TextPrimary)
        }
    }
}

@Composable
internal fun ScreenTopBar(title: String, onBack: () -> Unit) {
    Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Surface(color = CardWhite, shape = CircleShape, shadowElevation = 8.dp) {
            IconButton(onClick = onBack, modifier = Modifier.size(42.dp)) {
                Text(
                    text = "‹",
                    color = TextPrimary,
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Bold
                )
            }
        }
        Text(
            text = title,
            modifier = Modifier.weight(1f),
            textAlign = TextAlign.Center,
            color = TextPrimary,
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.ExtraBold
        )
        RoundSmallButton(text = "☆")
    }
}

@Composable
internal fun ImageInfoCard(bitmap: Bitmap?, hasImage: Boolean, onPickImage: () -> Unit) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(26.dp),
        colors = CardDefaults.cardColors(containerColor = CardWhite)
    ) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Text(
                text = "Исходное изображение",
                color = TextPrimary,
                style = MaterialTheme.typography.labelLarge,
                fontWeight = FontWeight.Bold
            )

            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(
                    modifier = Modifier
                        .size(width = 138.dp, height = 82.dp)
                        .clip(RoundedCornerShape(16.dp))
                        .background(SoftGray),
                    contentAlignment = Alignment.Center
                ) {
                    if (bitmap != null) {
                        Image(
                            bitmap = bitmap.asImageBitmap(),
                            contentDescription = "Selected image",
                            modifier = Modifier.fillMaxSize(),
                            contentScale = ContentScale.Crop
                        )
                    } else {
                        Text(text = "Фото", color = TextSecondary, style = MaterialTheme.typography.bodySmall)
                    }
                }

                Spacer(modifier = Modifier.width(14.dp))

                Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
                    Text(
                        text = if (hasImage) "Выбрано изображение" else "Изображение не выбрано",
                        color = TextPrimary,
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        text = if (hasImage) "Готово к обработке" else "Выберите файл из assets/sprite",
                        color = TextSecondary,
                        style = MaterialTheme.typography.bodySmall
                    )
                }
            }

            Button(
                onClick = onPickImage,
                modifier = Modifier
                    .fillMaxWidth()
                    .height(52.dp),
                shape = RoundedCornerShape(18.dp),
                colors = ButtonDefaults.buttonColors(containerColor = Accent, contentColor = Color.White)
            ) {
                Text(text = if (hasImage) "▣ Заменить изображение" else "▣ Выбрать изображение", fontWeight = FontWeight.Bold)
            }
        }
    }
}

@Composable
internal fun GroupCard(group: DesignMethodGroup, onClick: () -> Unit) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable { onClick() },
        shape = RoundedCornerShape(22.dp),
        colors = CardDefaults.cardColors(containerColor = CardWhite)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(14.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            CircleIcon(icon = group.icon, tint = group.tint, bg = group.bg, size = 48.dp)
            Spacer(modifier = Modifier.width(14.dp))
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                Text(text = group.title, color = TextPrimary, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Bold)
                Text(text = group.subtitle, color = TextSecondary, style = MaterialTheme.typography.bodySmall)
            }
            Text(text = "›", color = TextSecondary, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
internal fun MethodCard(method: DesignMethod, enabled: Boolean, onClick: () -> Unit) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(enabled = enabled) { onClick() },
        shape = RoundedCornerShape(22.dp),
        colors = CardDefaults.cardColors(containerColor = if (enabled) CardWhite else SoftGray)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(14.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            CircleIcon(icon = method.icon, tint = method.tint, bg = method.bg, size = 48.dp)
            Spacer(modifier = Modifier.width(14.dp))
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                Text(
                    text = method.title,
                    color = if (enabled) TextPrimary else TextSecondary,
                    style = MaterialTheme.typography.bodyLarge,
                    fontWeight = FontWeight.Bold
                )
                Text(text = method.description, color = TextSecondary, style = MaterialTheme.typography.bodySmall)
            }
            Text(text = "›", color = TextSecondary, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
internal fun CircleIcon(icon: String, tint: Color, bg: Color, size: androidx.compose.ui.unit.Dp) {
    Box(
        modifier = Modifier
            .size(size)
            .clip(RoundedCornerShape(16.dp))
            .background(bg),
        contentAlignment = Alignment.Center
    ) {
        Text(text = icon, color = tint, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.ExtraBold)
    }
}

@Composable
internal fun StatusCard(text: String, isLoading: Boolean, isError: Boolean) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(20.dp),
        colors = CardDefaults.cardColors(containerColor = if (isError) ErrorSoft else CardWhite)
    ) {
        Row(modifier = Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
            if (isLoading) {
                CircularProgressIndicator(modifier = Modifier.size(20.dp), strokeWidth = 2.dp, color = Accent)
                Spacer(modifier = Modifier.width(12.dp))
            }
            Text(text = text, color = if (isError) ErrorText else TextSecondary, style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable
internal fun ResultPlaceholder(text: String, isLoading: Boolean) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .aspectRatio(0.72f),
        shape = RoundedCornerShape(28.dp),
        colors = CardDefaults.cardColors(containerColor = CardWhite)
    ) {
        Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp)) {
                if (isLoading) CircularProgressIndicator(color = Accent)
                Text(text = text, color = TextSecondary, style = MaterialTheme.typography.bodyMedium)
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun BenefitsBlock() {
    FlowRow(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        BenefitItem("✓", "Профессионально", "Алгоритмы обработки", SoftPurple, Accent)
        BenefitItem("⚡", "Быстро", "Обработка через backend", SoftOrange, Color(0xFFFF8A00))
        BenefitItem("🔒", "Локально", "Django на вашем ПК", SoftGreen, Color(0xFF2CAD5B))
        BenefitItem("♡", "Сохранение", "Экспорт результата", SoftPink, Color(0xFFE84890))
    }
}

@Composable
private fun BenefitItem(icon: String, title: String, subtitle: String, bg: Color, tint: Color) {
    Row(modifier = Modifier.widthIn(min = 150.dp, max = 210.dp), verticalAlignment = Alignment.CenterVertically) {
        CircleIcon(icon = icon, tint = tint, bg = bg, size = 46.dp)
        Spacer(modifier = Modifier.width(10.dp))
        Column {
            Text(text = title, color = TextPrimary, style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.Bold)
            Text(text = subtitle, color = TextSecondary, style = MaterialTheme.typography.bodySmall)
        }
    }
}


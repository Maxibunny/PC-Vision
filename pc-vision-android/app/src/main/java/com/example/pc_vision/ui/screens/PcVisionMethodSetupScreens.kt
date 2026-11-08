package com.example.pc_vision.ui.screens

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import kotlin.math.min

/** Формы настройки исходных алгоритмов CV. */
@Composable
internal fun GrayscaleWeightedSetupScreen(
    rWeight: String,
    gWeight: String,
    bWeight: String,
    normalize: Boolean,
    invert: Boolean,
    isLoading: Boolean,
    message: String,
    onRWeightChange: (String) -> Unit,
    onGWeightChange: (String) -> Unit,
    onBWeightChange: (String) -> Unit,
    onNormalizeChange: (Boolean) -> Unit,
    onInvertChange: (Boolean) -> Unit,
    onBack: () -> Unit,
    onApply: () -> Unit
) {
    SetupScaffold(
        title = "Полутоновое взвешенное",
        description = "Настройте вклад каждого RGB-канала через ползунки.",
        isLoading = isLoading,
        message = message,
        applyText = "Применить метод",
        onBack = onBack,
        onApply = onApply
    ) {
        SliderParam(
            title = "Вес красного канала R",
            value = rWeight,
            range = 0f..1.5f,
            decimals = 3,
            onValueChange = onRWeightChange
        )
        SliderParam(
            title = "Вес зелёного канала G",
            value = gWeight,
            range = 0f..1.5f,
            decimals = 3,
            onValueChange = onGWeightChange
        )
        SliderParam(
            title = "Вес синего канала B",
            value = bWeight,
            range = 0f..1.5f,
            decimals = 3,
            onValueChange = onBWeightChange
        )
        ToggleButton(
            text = if (normalize) "Нормализация весов: Да" else "Нормализация весов: Нет",
            selected = normalize,
            onClick = { onNormalizeChange(!normalize) },
            modifier = Modifier.fillMaxWidth()
        )
        ToggleButton(
            text = if (invert) "Инверсия: Да" else "Инверсия: Нет",
            selected = invert,
            onClick = { onInvertChange(!invert) },
            modifier = Modifier.fillMaxWidth()
        )
    }
}

@Composable
internal fun GrayscaleAverageSetupScreen(
    mode: String,
    invert: Boolean,
    isLoading: Boolean,
    message: String,
    onModeChange: (String) -> Unit,
    onInvertChange: (Boolean) -> Unit,
    onBack: () -> Unit,
    onApply: () -> Unit
) {
    SetupScaffold(
        title = "Полутоновое среднее",
        description = "Выберите формулу перевода изображения в оттенки серого.",
        isLoading = isLoading,
        message = message,
        applyText = "Применить метод",
        onBack = onBack,
        onApply = onApply
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            ToggleButton("Среднее", mode == "average", { onModeChange("average") }, Modifier.weight(1f))
            ToggleButton("Светлота", mode == "lightness", { onModeChange("lightness") }, Modifier.weight(1f))
        }
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            ToggleButton("Макс", mode == "max", { onModeChange("max") }, Modifier.weight(1f))
            ToggleButton("Мин", mode == "min", { onModeChange("min") }, Modifier.weight(1f))
        }
        ToggleButton(
            text = if (invert) "Инверсия: Да" else "Инверсия: Нет",
            selected = invert,
            onClick = { onInvertChange(!invert) },
            modifier = Modifier.fillMaxWidth()
        )
    }
}

@Composable
internal fun LinearContrastSetupScreen(
    contrastMode: String,
    perChannel: Boolean,
    inMin: String,
    inMax: String,
    outMin: String,
    outMax: String,
    clipLow: String,
    clipHigh: String,
    invert: Boolean,
    isLoading: Boolean,
    message: String,
    onContrastModeChange: (String) -> Unit,
    onPerChannelChange: (Boolean) -> Unit,
    onInMinChange: (String) -> Unit,
    onInMaxChange: (String) -> Unit,
    onOutMinChange: (String) -> Unit,
    onOutMaxChange: (String) -> Unit,
    onClipLowChange: (String) -> Unit,
    onClipHighChange: (String) -> Unit,
    onInvertChange: (Boolean) -> Unit,
    onBack: () -> Unit,
    onApply: () -> Unit
) {
    SetupScaffold(
        title = "Линейная коррекция",
        description = "Растяжение диапазона яркости. Все числовые параметры теперь задаются ползунками.",
        isLoading = isLoading,
        message = message,
        applyText = "Применить коррекцию",
        onBack = onBack,
        onApply = onApply
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            ToggleButton("Auto", contrastMode == "auto", { onContrastModeChange("auto") }, Modifier.weight(1f))
            ToggleButton("Manual", contrastMode == "manual", { onContrastModeChange("manual") }, Modifier.weight(1f))
        }
        ToggleButton(
            text = if (perChannel) "Обработка RGB отдельно" else "Общий диапазон яркости",
            selected = perChannel,
            onClick = { onPerChannelChange(!perChannel) },
            modifier = Modifier.fillMaxWidth()
        )
        if (contrastMode == "manual") {
            SliderParam("Input min", inMin, 0f..254f, decimals = 0, onValueChange = onInMinChange)
            SliderParam("Input max", inMax, 1f..255f, decimals = 0, onValueChange = onInMaxChange)
        } else {
            SliderParam("Обрезка теней, %", clipLow, 0f..10f, decimals = 2, onValueChange = onClipLowChange)
            SliderParam("Обрезка светов, %", clipHigh, 0f..10f, decimals = 2, onValueChange = onClipHighChange)
        }
        SliderParam("Output min", outMin, 0f..255f, decimals = 0, onValueChange = onOutMinChange)
        SliderParam("Output max", outMax, 0f..255f, decimals = 0, onValueChange = onOutMaxChange)
        ToggleButton(
            text = if (invert) "Инверсия: Да" else "Инверсия: Нет",
            selected = invert,
            onClick = { onInvertChange(!invert) },
            modifier = Modifier.fillMaxWidth()
        )
    }
}

@Composable
internal fun GammaCorrectionSetupScreen(
    gamma: String,
    gain: String,
    offset: String,
    channel: String,
    invert: Boolean,
    isLoading: Boolean,
    message: String,
    onGammaChange: (String) -> Unit,
    onGainChange: (String) -> Unit,
    onOffsetChange: (String) -> Unit,
    onChannelChange: (String) -> Unit,
    onInvertChange: (Boolean) -> Unit,
    onBack: () -> Unit,
    onApply: () -> Unit
) {
    SetupScaffold(
        title = "Гамма-коррекция",
        description = "Gamma < 1 осветляет, Gamma > 1 затемняет. Gain усиливает результат, Offset сдвигает яркость.",
        isLoading = isLoading,
        message = message,
        applyText = "Применить гамму",
        onBack = onBack,
        onApply = onApply
    ) {
        SliderParam("Gamma", gamma, 0.1f..3f, decimals = 2, onValueChange = onGammaChange)
        SliderParam("Gain", gain, 0f..3f, decimals = 2, onValueChange = onGainChange)
        SliderParam("Offset", offset, -1f..1f, decimals = 2, onValueChange = onOffsetChange)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            ToggleButton("All", channel == "all", { onChannelChange("all") }, Modifier.weight(1f))
            ToggleButton("R", channel == "red", { onChannelChange("red") }, Modifier.weight(1f))
            ToggleButton("G", channel == "green", { onChannelChange("green") }, Modifier.weight(1f))
            ToggleButton("B", channel == "blue", { onChannelChange("blue") }, Modifier.weight(1f))
        }
        ToggleButton(
            text = if (invert) "Инверсия: Да" else "Инверсия: Нет",
            selected = invert,
            onClick = { onInvertChange(!invert) },
            modifier = Modifier.fillMaxWidth()
        )
    }
}

@Composable
internal fun BlurSetupScreen(
    radius: String,
    isLoading: Boolean,
    message: String,
    onRadiusChange: (String) -> Unit,
    onBack: () -> Unit,
    onApply: () -> Unit
) {
    SetupScaffold(
        title = "Размытие",
        description = "Настройте радиус размытия. Чем больше значение, тем сильнее сглаживание.",
        isLoading = isLoading,
        message = message,
        applyText = "Применить размытие",
        onBack = onBack,
        onApply = onApply
    ) {
        SliderParam("Radius", radius, 0f..20f, decimals = 2, onValueChange = onRadiusChange)
    }
}

@Composable
internal fun GrayWorldSetupScreen(
    strength: String,
    maxGain: String,
    statistic: String,
    preserveLuminance: Boolean,
    isLoading: Boolean,
    message: String,
    onStrengthChange: (String) -> Unit,
    onMaxGainChange: (String) -> Unit,
    onStatisticChange: (String) -> Unit,
    onPreserveLuminanceChange: (Boolean) -> Unit,
    onBack: () -> Unit,
    onApply: () -> Unit
) {
    SetupScaffold(
        title = "Серый мир",
        description = "Метод исправляет баланс белого, выравнивая значения R, G и B каналов.",
        isLoading = isLoading,
        message = message,
        applyText = "Применить серый мир",
        onBack = onBack,
        onApply = onApply
    ) {
        SliderParam("Strength", strength, 0f..1f, decimals = 2, onValueChange = onStrengthChange)
        SliderParam("Max gain", maxGain, 1f..10f, decimals = 2, onValueChange = onMaxGainChange)
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            ToggleButton("Mean", statistic == "mean", { onStatisticChange("mean") }, Modifier.weight(1f))
            ToggleButton("Median", statistic == "median", { onStatisticChange("median") }, Modifier.weight(1f))
        }
        ToggleButton(
            text = if (preserveLuminance) "Сохранять яркость: Да" else "Сохранять яркость: Нет",
            selected = preserveLuminance,
            onClick = { onPreserveLuminanceChange(!preserveLuminance) },
            modifier = Modifier.fillMaxWidth()
        )
    }
}

@Composable
internal fun ColorCorrectionSetupScreen(
    colorPairs: MutableList<ColorPairState>,
    strength: String,
    sigma: String,
    isLoading: Boolean,
    message: String,
    canPickPixel: Boolean,
    onStrengthChange: (String) -> Unit,
    onSigmaChange: (String) -> Unit,
    onAddPair: () -> Unit,
    onRemovePair: (Int) -> Unit,
    onSourceHexChange: (Int, String) -> Unit,
    onTargetHexChange: (Int, String) -> Unit,
    onOpenColorPicker: (Int, ColorEditTarget) -> Unit,
    onPickSourceFromImage: (Int) -> Unit,
    onBack: () -> Unit,
    onApply: () -> Unit
) {
    SetupScaffold(
        title = "Опорная цветокоррекция",
        description = "Настройте пары цветов. Числовые параметры задаются ползунками, цвета — через HEX, цветовой редактор или пипетку.",
        isLoading = isLoading,
        message = message,
        applyText = "Применить цветокоррекцию",
        onBack = onBack,
        onApply = onApply
    ) {
        colorPairs.forEachIndexed { index, pair ->
            ColorPairCard(
                index = index,
                sourceHex = pair.sourceHex,
                targetHex = pair.targetHex,
                canRemove = colorPairs.size > 1,
                canPickPixel = canPickPixel,
                onSourceChange = { hex -> onSourceHexChange(index, hex) },
                onTargetChange = { hex -> onTargetHexChange(index, hex) },
                onPickSourceColor = { onOpenColorPicker(index, ColorEditTarget.Source) },
                onPickTargetColor = { onOpenColorPicker(index, ColorEditTarget.Target) },
                onPickSourceFromImage = { onPickSourceFromImage(index) },
                onRemove = { onRemovePair(index) }
            )
        }

        FilledTonalButton(
            onClick = onAddPair,
            modifier = Modifier
                .fillMaxWidth()
                .height(52.dp),
            shape = RoundedCornerShape(18.dp),
            colors = ButtonDefaults.filledTonalButtonColors(
                containerColor = SoftGreen,
                contentColor = Color(0xFF2CAD5B)
            )
        ) {
            Text(text = "+ Добавить пару цветов", fontWeight = FontWeight.Bold)
        }

        SliderParam("Strength", strength, 0f..2f, decimals = 2, onValueChange = onStrengthChange)
        SliderParam("Sigma", sigma, 1f..200f, decimals = 2, onValueChange = onSigmaChange)
    }
}


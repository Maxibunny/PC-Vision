package com.example.pc_vision.ui.screens

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Slider
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.example.pc_vision.network.dto.ParameterDto
import java.util.Locale
import kotlin.math.roundToInt

/** Универсальные элементы настройки, без привязки к конкретному CV-методу. */
@Composable
internal fun DynamicParameterControl(
    parameter: ParameterDto,
    value: String,
    onChange: (String) -> Unit
) {
    val number = value.replace(',', '.').toDoubleOrNull()
    val valid = if (parameter.type == "float" || parameter.type == "integer") {
        number != null && number.isFinite() &&
            (parameter.type != "integer" || number % 1.0 == 0.0) &&
            (parameter.minValue == null || number >= parameter.minValue.toDouble()) &&
            (parameter.maxValue == null || number <= parameter.maxValue.toDouble())
    } else true

    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.42f))
    ) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Text(parameter.nameRu, style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                if (parameter.unit.isNotBlank()) {
                    Text(parameter.unit, style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            if (parameter.descriptionRu.isNotBlank()) {
                Text(parameter.descriptionRu, style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            when (parameter.type) {
                "boolean" -> {
                    Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(if (value == "true") "Включено" else "Выключено",
                            style = MaterialTheme.typography.bodyMedium)
                        Switch(checked = value.equals("true", ignoreCase = true),
                            onCheckedChange = { onChange(it.toString()) })
                    }
                }
                "enum" -> {
                    Row(modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        parameter.choices.forEach { choice ->
                            FilterChip(
                                selected = value == choice,
                                onClick = { onChange(choice) },
                                label = { Text(optionLabel(choice)) }
                            )
                        }
                    }
                }
                "float", "integer" -> {
                    val min = parameter.minValue
                    val max = parameter.maxValue
                    if (min != null && max != null && max > min) {
                        val step = (parameter.step ?: 0f).takeIf { it > 0f } ?: 0f
                        val possibleSteps = if (step > 0f) ((max - min) / step).roundToInt() - 1 else 0
                        Slider(
                            value = (number?.toFloat() ?: min).coerceIn(min, max),
                            onValueChange = { selected ->
                                val quantized = if (step > 0f) {
                                    (min + ((selected - min) / step).roundToInt() * step).coerceIn(min, max)
                                } else selected
                                onChange(if (parameter.type == "integer") quantized.roundToInt().toString()
                                         else formatNumeric(quantized))
                            },
                            valueRange = min..max,
                            steps = if (possibleSteps in 1..100) possibleSteps else 0
                        )
                    }
                    OutlinedTextField(
                        value = value,
                        onValueChange = onChange,
                        label = { Text("Точное значение") },
                        isError = !valid,
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(
                            keyboardType = if (parameter.type == "integer") KeyboardType.Number else KeyboardType.Decimal
                        ),
                        supportingText = {
                            val range = if (min != null && max != null) {
                                "Диапазон: ${formatNumeric(min)}…${formatNumeric(max)}"
                            } else ""
                            Text("$range  ·  По умолчанию: ${parameter.defaultText}")
                        },
                        modifier = Modifier.fillMaxWidth()
                    )
                }
                else -> {
                    OutlinedTextField(value = value, onValueChange = onChange,
                        label = { Text("Значение") }, modifier = Modifier.fillMaxWidth())
                }
            }
        }
    }
}

private fun formatNumeric(value: Float): String =
    String.format(Locale.US, "%.3f", value).trimEnd('0').trimEnd('.')

private fun optionLabel(value: String): String = when (value) {
    "black" -> "Чёрный"
    "white" -> "Белый"
    "gray" -> "Серый"
    "luminance" -> "По яркости"
    "channels" -> "По RGB-каналам"
    "average" -> "Среднее"
    "lightness" -> "Светлота"
    "max" -> "Максимум"
    "min" -> "Минимум"
    "auto" -> "Автоматически"
    "manual" -> "Вручную"
    "mean" -> "Среднее"
    "median" -> "Медиана"
    "all" -> "Все каналы"
    "red" -> "Красный"
    "green" -> "Зелёный"
    "blue" -> "Синий"
    else -> value
}

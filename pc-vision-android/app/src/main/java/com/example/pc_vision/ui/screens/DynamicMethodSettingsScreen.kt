package com.example.pc_vision.ui.screens

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.example.pc_vision.network.dto.MethodDto
import com.example.pc_vision.network.dto.ParameterDto
import kotlin.math.roundToInt

/** Экран одного метода. Создаётся непосредственно из /api/methods/. */
@Composable
fun DynamicMethodSettingsScreen(
    method: MethodDto,
    values: Map<String, String>,
    loading: Boolean,
    message: String,
    onChange: (String, String) -> Unit,
    onBack: () -> Unit,
    onApply: () -> Unit
) {
    val valid = method.parameters.all { param ->
        val value = values[param.key] ?: param.defaultText
        when (param.type) {
            "float", "integer" -> {
                val number = value.replace(',', '.').toDoubleOrNull()
                number != null && number.isFinite() &&
                    (param.type != "integer" || number % 1.0 == 0.0) &&
                    (param.minValue == null || number >= param.minValue) &&
                    (param.maxValue == null || number <= param.maxValue)
            }
            "enum" -> value in param.choices
            else -> true
        }
    }
    val cropBoundsValid = if (method.methodId == "crop") {
        val left = values["left"]?.toDoubleOrNull() ?: 0.0
        val top = values["top"]?.toDoubleOrNull() ?: 0.0
        val right = values["right"]?.toDoubleOrNull() ?: 100.0
        val bottom = values["bottom"]?.toDoubleOrNull() ?: 100.0
        left < right && top < bottom
    } else true
    val weightsValid = if (method.methodId == "grayscale_custom_weights" &&
        (values["normalize"] ?: "true").equals("true", ignoreCase = true)) {
        listOf("r_weight", "g_weight", "b_weight")
            .sumOf { key -> (values[key] ?: method.parameters.firstOrNull { it.key == key }?.defaultText)
                ?.toDoubleOrNull() ?: 0.0 } > 0.0
    } else true
    val canApply = valid && cropBoundsValid && weightsValid

    Column(
        modifier = Modifier.fillMaxSize().safeDrawingPadding().verticalScroll(rememberScrollState())
            .padding(18.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        TextButton(onClick = onBack) { Text("‹ К списку методов") }
        Text(method.nameRu, style = MaterialTheme.typography.headlineSmall)
        Text(method.descriptionRu, style = MaterialTheme.typography.bodyMedium)
        method.parameters.forEach { p ->
            ParameterField(p, values[p.key] ?: p.defaultText, onChange = { onChange(p.key, it) })
        }
        if (method.parameters.isEmpty()) {
            Text("Для этого метода дополнительных параметров нет.")
        }
        if (message.startsWith("Ошибка")) {
            Text(message, color = MaterialTheme.colorScheme.error)
        }
        Button(
            modifier = Modifier.fillMaxWidth(),
            enabled = canApply && !loading,
            onClick = onApply
        ) {
            if (loading) CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp)
            else Text("Применить")
        }
        if (!canApply) Text("Проверьте значения и взаимные ограничения параметров.", color = MaterialTheme.colorScheme.error)
    }
}

@Composable
private fun ParameterField(p: ParameterDto, value: String, onChange: (String) -> Unit) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(p.nameRu, style = MaterialTheme.typography.titleSmall)
            when (p.type) {
                "boolean" -> {
                    Switch(
                        checked = value.equals("true", ignoreCase = true),
                        onCheckedChange = { onChange(it.toString()) }
                    )
                }
                "enum" -> {
                    p.choices.forEach { option ->
                        Row {
                            RadioButton(selected = value == option, onClick = { onChange(option) })
                            TextButton(onClick = { onChange(option) }) { Text(option) }
                        }
                    }
                }
                "float", "integer" -> {
                    val min = p.minValue
                    val max = p.maxValue
                    val parsed = value.replace(',', '.').toFloatOrNull()
                    if (min != null && max != null && max > min) {
                        Slider(
                            value = (parsed ?: min).coerceIn(min, max),
                            onValueChange = { newValue ->
                                if (p.type == "integer") onChange(newValue.roundToInt().toString())
                                else onChange("%.3f".format(java.util.Locale.US, newValue))
                            },
                            valueRange = min..max
                        )
                    }
                    OutlinedTextField(
                        value = value, onValueChange = onChange,
                        label = { Text(if (p.type == "integer") "Целое значение" else "Числовое значение") },
                        isError = parsed == null || !parsed.isFinite() ||
                            (min != null && parsed < min) || (max != null && parsed > max) ||
                            (p.type == "integer" && parsed % 1f != 0f),
                        singleLine = true, modifier = Modifier.fillMaxWidth()
                    )
                }
                else -> OutlinedTextField(
                    value = value, onValueChange = onChange,
                    singleLine = false, modifier = Modifier.fillMaxWidth()
                )
            }
        }
    }
}

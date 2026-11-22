package com.example.pc_vision.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.horizontalScroll
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.example.pc_vision.network.dto.MethodDto

/** S21: parameter editing driven only by MethodDto from /api/methods/. */
@Composable
internal fun MethodParameterEditor(
    method: MethodDto,
    values: Map<String, String>,
    loading: Boolean,
    onChange: (String, String) -> Unit,
    onPickNeutral: (() -> Unit)? = null,
) {
    var query by rememberSaveable(method.methodId) { mutableStateOf("") }
    var showAll by rememberSaveable(method.methodId) { mutableStateOf(false) }
    var changedOnly by rememberSaveable(method.methodId) { mutableStateOf(false) }

    val changed = method.parameters.filter { p ->
        hasModifiedValue(values[p.key] ?: p.defaultText, p.defaultText, p.type)
    }
    val eligible = method.parameters.filter { param ->
        !(method.methodId in setOf("document_scan", "document_perspective") &&
            param.group == "Углы листа" && (values["corner_mode"] ?: "auto") != "manual") &&
        !(method.methodId == "document_scan" && param.group == "Чёрно-белый режим" &&
            (values["color_mode"] ?: "bw") != "bw")
    }
    val grouped = eligible.groupBy { it.group.ifBlank { "Основные параметры" } }
    // Always display the first group. Other groups remain reachable in one tap.
    val primaryGroup = if ("Основные параметры" in grouped) "Основные параметры"
        else grouped.keys.firstOrNull()
    val filtered = eligible.filter { param ->
        val changedNow = hasModifiedValue(values[param.key] ?: param.defaultText, param.defaultText, param.type)
        (!changedOnly || changedNow) &&
            matchesParameterQuery(query, param.key, param.nameRu, param.descriptionRu,
                                  param.group, param.unit) &&
            (showAll || query.isNotBlank() || changedOnly || param.group.ifBlank { "Основные параметры" } == primaryGroup)
    }

    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text("Параметры", style = MaterialTheme.typography.titleMedium)
            TextButton(onClick = {
                method.parameters.forEach { onChange(it.key, it.defaultText) }
            }, enabled = !loading && changed.isNotEmpty()) { Text("Сбросить всё") }
        }
        Text("Изменено: ${changed.size} из ${method.parameters.size}",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant)
        if (method.parameters.size >= 5) {
            OutlinedTextField(
                value = query, onValueChange = { query = it },
                label = { Text("Найти параметр") },
                placeholder = { Text("Например, радиус, цвет, угол") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth()
            )
        }
        if (grouped.size > 1 || changed.isNotEmpty()) {
            Row(modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (grouped.size > 1) {
                    FilterChip(
                        selected = showAll,
                        onClick = { showAll = !showAll },
                        label = { Text(if (showAll) "Все группы" else "Доп. настройки (${grouped.size - 1})") }
                    )
                }
                FilterChip(
                    selected = changedOnly,
                    onClick = { changedOnly = !changedOnly },
                    enabled = changed.isNotEmpty() || changedOnly,
                    label = { Text("Изменённые (${changed.size})") }
                )
            }
        }
        filtered.groupBy { it.group.ifBlank { "Основные параметры" } }.forEach { (group, parameters) ->
            Text(group, style = MaterialTheme.typography.titleSmall,
                color = MaterialTheme.colorScheme.primary)
            parameters.forEach { param ->
                DynamicParameterControl(
                    parameter = param,
                    value = values[param.key] ?: param.defaultText,
                    onChange = { if (!loading) onChange(param.key, it) },
                    onPickColor = if (param.key == "neutral_hex" && !loading) onPickNeutral else null
                )
            }
        }
        if (method.parameters.isEmpty()) {
            Text("Метод не требует параметров.", style = MaterialTheme.typography.bodyMedium)
        } else if (filtered.isEmpty()) {
            Text("Параметры не найдены. Сбросьте поиск или фильтр.",
                style = MaterialTheme.typography.bodyMedium)
            TextButton(onClick = { query = ""; changedOnly = false; showAll = true }) {
                Text("Показать все параметры")
            }
        } else if (!showAll && query.isBlank() && !changedOnly && grouped.size > 1) {
            TextButton(onClick = { showAll = true }) {
                Text("Показать остальные группы параметров")
            }
        }
    }
}

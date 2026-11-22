package com.example.pc_vision.ui.screens

/** Pure UI rules; no hardcoded method IDs or duplicate parameter schemas. */
internal fun matchesParameterQuery(
    query: String,
    key: String,
    title: String,
    description: String,
    group: String,
    unit: String
): Boolean {
    val needle = query.trim().lowercase()
    return needle.isEmpty() || listOf(key, title, description, group, unit)
        .any { it.lowercase().contains(needle) }
}

internal fun hasModifiedValue(value: String, defaultText: String, type: String): Boolean {
    val current = value.trim()
    val initial = defaultText.trim()
    if (type == "float" || type == "integer") {
        val a = current.replace(',', '.').toDoubleOrNull()
        val b = initial.replace(',', '.').toDoubleOrNull()
        if (a != null && b != null && a.isFinite() && b.isFinite()) return a != b
    }
    return current != initial
}

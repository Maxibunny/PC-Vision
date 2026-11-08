package com.example.pc_vision.ui.screens

import com.example.pc_vision.network.dto.MethodDto

/** Проверка формы для UX: сервер независимо валидирует ту же схему. */
internal fun formErrors(method: MethodDto, values: Map<String, String>): List<String> {
    val errors = mutableListOf<String>()
    val lookup = method.parameters.associateBy { it.key }
    fun raw(key: String) = values[key] ?: lookup[key]?.defaultText.orEmpty()
    fun value(key: String) = raw(key).replace(',', '.').toDoubleOrNull()

    method.parameters.forEach { param ->
        val text = raw(param.key)
        when (param.type) {
            "float", "integer" -> {
                val number = text.replace(',', '.').toDoubleOrNull()
                if (number == null || !number.isFinite() ||
                    (param.type == "integer" && number % 1.0 != 0.0) ||
                    (param.minValue != null && number < param.minValue.toDouble()) ||
                    (param.maxValue != null && number > param.maxValue.toDouble())) {
                    errors.add("${param.nameRu}: значение вне допустимого диапазона")
                }
            }
            "enum" -> if (text !in param.choices) errors.add("${param.nameRu}: выберите вариант")
            "boolean" -> if (text != "true" && text != "false") errors.add("${param.nameRu}: неверное значение")
        }
    }

    // Keep the UI consistent with the server's odd-kernel validation.
    if (method.methodId in setOf("gaussian_filter", "median_filter", "bilateral_filter")) {
        val kernelKey = if (method.methodId == "bilateral_filter") "diameter" else "kernel_size"
        val kernel = value(kernelKey)
        if (kernel != null && kernel.isFinite() && kernel % 2.0 != 1.0) {
            errors.add("Размер ядра должен быть нечётным: 3, 5, 7 и т.д.")
        }
    }

    if (method.methodId == "white_balance" &&
        !Regex("^#[0-9a-fA-F]{6}$").matches(raw("neutral_hex"))) {
        errors.add("Цвет нейтральной области: используйте HEX #RRGGBB")
    }
    if (method.methodId == "auto_white_balance" &&
        (value("min_luma") ?: 0.0) >= (value("max_luma") ?: 255.0)) {
        errors.add("Автобаланс: минимальная яркость должна быть меньше максимальной")
    }
    if (method.methodId == "crop" &&
        ((value("left") ?: 0.0) >= (value("right") ?: 100.0) ||
         (value("top") ?: 0.0) >= (value("bottom") ?: 100.0))) {
        errors.add("Границы кадра: правая и нижняя должны быть больше левой и верхней")
    }
    if (method.methodId == "grayscale_custom_weights" && raw("normalize") == "true" &&
        listOf("r_weight", "g_weight", "b_weight").sumOf { value(it) ?: 0.0 } <= 0.0) {
        errors.add("Сумма весов RGB должна быть положительной")
    }
    if (method.methodId == "levels_correction" &&
        ((value("black_point") ?: 0.0) >= (value("white_point") ?: 255.0) ||
         (value("output_black") ?: 0.0) >= (value("output_white") ?: 255.0))) {
        errors.add("Уровни: чёрная точка должна быть меньше белой")
    }
    return errors.distinct()
}

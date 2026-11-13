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
    if (method.methodId in setOf(
            "gaussian_filter", "median_filter", "bilateral_filter", "box_blur",
            "erosion", "dilation", "opening", "closing", "morph_gradient",
            "sobel_edges", "laplacian_edges"
        )) {
        val kernelKey = if (method.methodId == "bilateral_filter") "diameter" else "kernel_size"
        val kernel = value(kernelKey)
        if (kernel != null && kernel.isFinite() && kernel % 2.0 != 1.0) {
            errors.add("Размер ядра должен быть нечётным: 3, 5, 7 и т.д.")
        }
    }

    if (method.methodId in setOf("otsu_threshold", "canny_edges")) {
        val blur = value("blur_size")
        if (blur != null && blur.isFinite() && blur % 2.0 != 1.0) {
            errors.add("Предварительное размытие: размер должен быть нечётным")
        }
    }
    if (method.methodId in setOf("adaptive_mean_threshold", "adaptive_gaussian_threshold")) {
        val block = value("block_size")
        if (block != null && block.isFinite() && block % 2.0 != 1.0) {
            errors.add("Локальный порог: размер окна должен быть нечётным")
        }
    }
    if (method.methodId == "canny_edges") {
        val aperture = value("aperture_size")
        if (aperture != null && aperture.isFinite() && aperture % 2.0 != 1.0) {
            errors.add("Canny: размер ядра Sobel должен быть нечётным")
        }
        val low = value("low_threshold")
        val high = value("high_threshold")
        if (low != null && high != null && low >= high) {
            errors.add("Canny: нижний порог должен быть меньше верхнего")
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
    if (method.methodId in setOf("connected_components", "remove_small_objects", "fill_holes", "region_growing") &&
        value("connectivity") !in setOf(4.0, 8.0)) {
        errors.add("Связность компонентов должна быть 4 или 8")
    }
    if (method.methodId == "color_mask_hsv" &&
        ((value("saturation_min") ?: 0.0) > (value("saturation_max") ?: 255.0) ||
         (value("value_min") ?: 0.0) > (value("value_max") ?: 255.0))) {
        errors.add("HSV: нижний предел S/V должен быть не выше верхнего")
    }
    if (method.methodId == "grabcut_foreground" &&
        ((value("rect_left") ?: 0.0) + 2 > (value("rect_right") ?: 100.0) ||
         (value("rect_top") ?: 0.0) + 2 > (value("rect_bottom") ?: 100.0))) {
        errors.add("GrabCut: минимальный размер прямоугольника — 2% по каждой оси")
    }
    if (method.methodId == "watershed_split" && (value("kernel_size") ?: 3.0) % 2.0 != 1.0) {
        errors.add("Watershed: размер ядра должен быть нечётным")
    }
    if (method.methodId == "fft_band_pass" &&
        (value("low_percent") ?: 0.0) >= (value("high_percent") ?: 100.0)) {
        errors.add("FFT: нижняя граница полосы должна быть меньше верхней")
    }
    if (method.methodId == "harris_corners" && value("aperture_size") !in setOf(3.0, 5.0, 7.0)) {
        errors.add("Harris: размер Sobel должен быть 3, 5 или 7")
    }
    if (method.methodId == "hough_lines" &&
        (value("canny_low") ?: 0.0) >= (value("canny_high") ?: 255.0)) {
        errors.add("Хафф: нижний порог Canny должен быть меньше верхнего")
    }
    if (method.methodId == "hough_circles" &&
        (value("min_radius") ?: 0.0) >= (value("max_radius") ?: 500.0)) {
        errors.add("Хафф: минимальный радиус должен быть меньше максимального")
    }
    if (method.methodId == "fft_notch_reject") {
        val x = value("frequency_x") ?: 0.0
        val y = value("frequency_y") ?: 0.0
        if (x * x + y * y < 25.0) {
            errors.add("FFT: частоту нужно выбрать дальше 5% от центра спектра")
        }
    }
    if (method.methodId in setOf("document_binarization", "document_scan")) {
        val key = if (method.methodId == "document_scan") "threshold_block" else "block_size"
        val n = value(key)
        if (n != null && n % 2.0 != 1.0) errors.add("Документ: окно порога должно быть нечётным")
    }
    if (method.methodId in setOf("document_perspective", "document_scan") && raw("corner_mode") == "manual") {
        val keys = listOf("tl_x", "tl_y", "tr_x", "tr_y", "br_x", "br_y", "bl_x", "bl_y")
        val coords = keys.map { value(it) }
        if (coords.any { it == null } || !validDocumentCornerPolygon(coords.filterNotNull().map { it.toFloat() })) {
            errors.add("Углы листа: выберите четыре точки по часовой стрелке без пересечений")
        }
    }
    if (method.methodId == "apply_colormap" &&
        (value("low") ?: 0.0) >= (value("high") ?: 255.0)) {
        errors.add("Псевдоцвет: нижняя граница должна быть меньше верхней")
    }
    return errors.distinct()
}

package com.example.pc_vision.ui.screens

import androidx.compose.ui.graphics.Color
import com.example.pc_vision.network.dto.MethodDto

/** Адаптер серверного реестра методов к категориям Android. */
/** Отображение любого метода сервера без изменений кода каталога Android. */
internal fun createCatalogGroups(catalog: List<MethodDto>): List<DesignMethodGroup> {
    return catalog.groupBy { it.category }.map { (category, methods) ->
        val tint = when (category) {
            "Отражения", "Геометрия" -> Accent
            "Градации серого" -> Color(0xFF4C93FF)
            "Контраст" -> Color(0xFFFF8A00)
            "Цветокоррекция" -> Color(0xFF2CAD5B)
            "Размытие и шум" -> Color(0xFF6577D8)
            "Порог" -> Color(0xFFCA7626)
            "Морфология" -> Color(0xFF0C928A)
            "Границы и контуры" -> Color(0xFFB65AA5)
            "Сегментация и маски" -> Color(0xFF327D6B)
            "Аналитика изображения" -> Color(0xFF3C7899)
            "Частотная обработка" -> Color(0xFF7847A6)
            "Ключевые точки" -> Color(0xFF3974B6)
            "Геометрические объекты" -> Color(0xFFAF662C)
            "Сопоставление изображений" -> Color(0xFF197F96)
            "Фотоулучшение" -> Color(0xFF347A63)
            "Художественные эффекты" -> Color(0xFF9B4CAC)
            "Цветовые карты" -> Color(0xFFBE6840)
            "Научная обработка" -> Color(0xFF3C7D9D)
            "Сравнение и метрики" -> Color(0xFF22669D)
            else -> Accent
        }
        val bg = when (category) {
            "Градации серого" -> SoftBlue
            "Контраст" -> SoftOrange
            "Цветокоррекция" -> SoftGreen
            "Размытие и шум" -> SoftBlue
            "Порог" -> SoftOrange
            "Морфология" -> SoftGreen
            "Границы и контуры" -> SoftPurple
            "Сегментация и маски" -> SoftGreen
            "Аналитика изображения" -> SoftBlue
            "Частотная обработка" -> SoftPurple
            "Ключевые точки" -> SoftBlue
            "Геометрические объекты" -> SoftOrange
            "Сопоставление изображений" -> SoftBlue
            "Фотоулучшение" -> SoftGreen
            "Художественные эффекты" -> SoftPurple
            "Цветовые карты" -> SoftOrange
            "Научная обработка" -> SoftBlue
            "Сравнение и метрики" -> SoftBlue
            else -> SoftPurple
        }
        DesignMethodGroup(
            title = category,
            subtitle = "Методов: ${methods.size}",
            icon = "◈", tint = tint, bg = bg,
            methods = methods.map { method ->
                DesignMethod(
                    key = method.methodId,
                    title = method.nameRu,
                    description = method.descriptionRu,
                    icon = "◈", tint = tint, bg = bg
                )
            }
        )
    }
}

internal fun createDesignGroups(): List<DesignMethodGroup> {
    return listOf(
        DesignMethodGroup(
            title = "Отражения",
            subtitle = "Изменение направления изображения",
            icon = "↔",
            tint = Accent,
            bg = SoftPurple,
            methods = listOf(
                DesignMethod(
                    key = "flip_horizontal",
                    title = "Отразить по горизонтали",
                    description = "Зеркальное отражение изображения",
                    icon = "↔",
                    tint = Accent,
                    bg = SoftPurple
                )
            )
        ),
        DesignMethodGroup(
            title = "Градации серого",
            subtitle = "Преобразование изображения в оттенки серого",
            icon = "◐",
            tint = Color(0xFF4C93FF),
            bg = SoftBlue,
            methods = listOf(
                DesignMethod(
                    key = "grayscale_weighted",
                    title = "Полутоновое взвешенное",
                    description = "С учетом восприятия RGB-каналов",
                    icon = "◐",
                    tint = Color(0xFF4C93FF),
                    bg = SoftBlue
                ),
                DesignMethod(
                    key = "grayscale_average",
                    title = "Полутоновое среднее",
                    description = "Среднее значение RGB-каналов",
                    icon = "○",
                    tint = Color(0xFF4C93FF),
                    bg = SoftBlue
                )
            )
        ),
        DesignMethodGroup(
            title = "Контраст",
            subtitle = "Коррекция яркости, контраста и гаммы",
            icon = "☀",
            tint = Color(0xFFFF8A00),
            bg = SoftOrange,
            methods = listOf(
                DesignMethod(
                    key = "linear_contrast",
                    title = "Линейная коррекция",
                    description = "Растяжение диапазона яркости",
                    icon = "◒",
                    tint = Color(0xFFFF8A00),
                    bg = SoftOrange
                ),
                DesignMethod(
                    key = "gamma_correction",
                    title = "Гамма-коррекция",
                    description = "Настройка гаммы изображения",
                    icon = "γ",
                    tint = Color(0xFFFF8A00),
                    bg = SoftOrange
                )
            )
        ),
        DesignMethodGroup(
            title = "Фильтры",
            subtitle = "Простые фильтры обработки изображения",
            icon = "✦",
            tint = Accent,
            bg = SoftPurple,
            methods = listOf(
                DesignMethod(
                    key = "blur",
                    title = "Размытие",
                    description = "Gaussian blur для сглаживания",
                    icon = "✦",
                    tint = Accent,
                    bg = SoftPurple
                )
            )
        ),
        DesignMethodGroup(
            title = "Цветокоррекция",
            subtitle = "Баланс и направленное изменение цветов",
            icon = "✿",
            tint = Color(0xFF2CAD5B),
            bg = SoftGreen,
            methods = listOf(
                DesignMethod(
                    key = "gray_world",
                    title = "Серый мир",
                    description = "Автоматический баланс белого",
                    icon = "✿",
                    tint = Color(0xFF2CAD5B),
                    bg = SoftGreen
                ),
                DesignMethod(
                    key = "color_correction",
                    title = "Коррекция с опорными цветами",
                    description = "Один или несколько цветов-ориентиров",
                    icon = "◎",
                    tint = Color(0xFF2CAD5B),
                    bg = SoftGreen
                )
            )
        )
    )
}


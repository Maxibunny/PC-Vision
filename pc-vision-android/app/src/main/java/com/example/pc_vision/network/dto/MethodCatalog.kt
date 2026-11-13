package com.example.pc_vision.network.dto

import com.google.gson.JsonElement
import com.google.gson.annotations.SerializedName

/** API-каталог: один источник параметров, пресетов и ограничений — Django. */
data class MethodCatalogResponse(
    val count: Int = 0,
    val methods: List<MethodDto> = emptyList()
)

data class MethodDto(
    @SerializedName("method_id") val methodId: String = "",
    @SerializedName("name_ru") val nameRu: String = "",
    @SerializedName("description_ru") val descriptionRu: String = "",
    val category: String = "",
    @SerializedName("input_types") val inputTypes: List<String> = listOf("IMAGE"),
    @SerializedName("output_types") val outputTypes: List<String> = emptyList(),
    val parameters: List<ParameterDto> = emptyList(),
    @SerializedName("use_cases") val useCases: List<String> = emptyList(),
    val limitations: List<String> = emptyList(),
    val presets: List<MethodPresetDto> = emptyList()
)

data class MethodPresetDto(
    @SerializedName("name_ru") val nameRu: String = "",
    val parameters: Map<String, JsonElement> = emptyMap()
)

data class ParameterDto(
    val key: String = "",
    @SerializedName("name_ru") val nameRu: String = "",
    @SerializedName("description_ru") val descriptionRu: String = "",
    val type: String = "",
    val default: JsonElement? = null,
    @SerializedName("min") val minValue: Float? = null,
    @SerializedName("max") val maxValue: Float? = null,
    val step: Float? = null,
    val choices: List<String> = emptyList(),
    val group: String = "Основные параметры",
    val unit: String = ""
) {
    val defaultText: String get() = default?.takeUnless { it.isJsonNull }?.asString ?: ""
}

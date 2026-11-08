package com.example.pc_vision.network.dto

import com.google.gson.JsonElement
import com.google.gson.annotations.SerializedName

/** API-каталог: имена и диапазоны приходят от Django, не дублируются в Android. */
data class MethodCatalogResponse(
    val count: Int = 0,
    val methods: List<MethodDto> = emptyList()
)

data class MethodDto(
    @SerializedName("method_id") val methodId: String = "",
    @SerializedName("name_ru") val nameRu: String = "",
    @SerializedName("description_ru") val descriptionRu: String = "",
    val category: String = "",
    val parameters: List<ParameterDto> = emptyList()
)

data class ParameterDto(
    val key: String = "",
    @SerializedName("name_ru") val nameRu: String = "",
    val type: String = "",
    val default: JsonElement? = null,
    @SerializedName("min") val minValue: Float? = null,
    @SerializedName("max") val maxValue: Float? = null,
    val step: Float? = null,
    val choices: List<String> = emptyList()
) {
    val defaultText: String get() = default?.takeUnless { it.isJsonNull }?.asString ?: ""
}

package com.example.pc_vision.network

import com.google.gson.annotations.SerializedName

/** Separate S17 AI catalog; readiness comes from installed checksum-verified model weights. */
data class NeuralStatusDto(
    @SerializedName("runtime_available") val runtimeAvailable: Boolean = false,
    @SerializedName("ready_count") val readyCount: Int = 0,
    val operations: List<NeuralOperationDto> = emptyList()
)

data class NeuralOperationDto(
    @SerializedName("method_id") val methodId: String,
    @SerializedName("name_ru") val nameRu: String,
    val category: String = "",
    @SerializedName("description_ru") val descriptionRu: String = "",
    val limitations: String = "",
    val type: String = "",
    val model: String = "",
    val license: String = "",
    val hardware: String = "",
    @SerializedName("model_installed") val modelInstalled: Boolean = false,
    val ready: Boolean = false,
    val parameters: List<NeuralParameterDto> = emptyList()
)

data class NeuralParameterDto(
    val key: String,
    @SerializedName("name_ru") val nameRu: String,
    val type: String,
    val default: Double,
    val min: Double,
    val max: Double,
    val step: Double
)

data class NeuralProcessDto(
    @SerializedName("method_id") val methodId: String,
    val processed: String,
    val model: String,
    @SerializedName("duration_ms") val durationMs: Long = 0,
    val metadata: Map<String, Any?>? = null,
    @SerializedName("generative_edit") val generativeEdit: Boolean = false
)

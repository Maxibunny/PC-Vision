package com.example.pc_vision.network

import com.google.gson.annotations.SerializedName

data class AiStatusDto(
    val provider: String? = null,
    val model: String? = null,
    val available: Boolean = false,
    @SerializedName("installed_models") val installedModels: List<String> = emptyList()
)

data class AiResponseDto(
    val reply: String,
    val model: String,
    @SerializedName("executed_tools") val executedTools: List<String> = emptyList(),
    @SerializedName("image_processed") val imageProcessed: Boolean = false,
    @SerializedName("duration_ms") val durationMs: Long? = null
)

package com.example.pc_vision.network

import com.google.gson.annotations.SerializedName

/** S15: a proposal is NOT execution. The server binds it to photo A/B and signs it. */
data class AiAgentPlanDto(
    @SerializedName("plan_token") val token: String,
    @SerializedName("tool_name") val toolName: String,
    @SerializedName("method_id") val methodId: String,
    @SerializedName("name_ru") val nameRu: String,
    val category: String,
    val parameters: Map<String, Any?> = emptyMap(),
    val reason: String = "",
    val confidence: Double? = null,
    @SerializedName("working_size") val workingSize: List<Int> = emptyList(),
    val downscaled: Boolean = false,
    @SerializedName("expires_in_seconds") val expiresInSeconds: Int = 300
)

data class AiAgentResultDto(
    @SerializedName("result_id") val resultId: String,
    @SerializedName("result_image") val resultImage: String,
    @SerializedName("tool_name") val toolName: String,
    @SerializedName("method_id") val methodId: String,
    @SerializedName("original_size") val originalSize: List<Int> = emptyList(),
    @SerializedName("working_size") val workingSize: List<Int> = emptyList(),
    val downscaled: Boolean = false,
    @SerializedName("executed_tools") val executedTools: List<String> = emptyList(),
    @SerializedName("image_processed") val imageProcessed: Boolean = false
)

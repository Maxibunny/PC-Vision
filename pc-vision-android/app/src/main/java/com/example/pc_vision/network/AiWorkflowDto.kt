package com.example.pc_vision.network

import com.google.gson.annotations.SerializedName

/** S16: server signs the entire workflow. A plan is not tool execution. */
data class AiWorkflowPlanDto(
    @SerializedName("plan_token") val token: String,
    val steps: List<AiWorkflowMethodDto> = emptyList(),
    @SerializedName("total_steps") val totalSteps: Int = 0,
    @SerializedName("working_size") val workingSize: List<Int> = emptyList(),
    val downscaled: Boolean = false,
    @SerializedName("expires_in_seconds") val expiresInSeconds: Int = 900
)

data class AiWorkflowMethodDto(
    @SerializedName("tool_name") val toolName: String,
    @SerializedName("method_id") val methodId: String,
    @SerializedName("name_ru") val nameRu: String,
    val category: String = "",
    val parameters: Map<String, Any?> = emptyMap(),
    val reason: String = ""
)

data class AiWorkflowAssessmentDto(
    val verdict: String = "uncertain",
    val reason: String = "",
    val source: String = "unavailable"
)

data class AiWorkflowMetricsDto(
    val mse: Double? = null,
    @SerializedName("psnr_db") val psnrDb: Double? = null,
    @SerializedName("comparison_possible") val comparisonPossible: Boolean = false
)

data class AiWorkflowStepDto(
    @SerializedName("result_image") val resultImage: String,
    @SerializedName("tool_name") val toolName: String,
    @SerializedName("method_id") val methodId: String,
    @SerializedName("name_ru") val nameRu: String = "",
    val category: String = "",
    val parameters: Map<String, Any?> = emptyMap(),
    @SerializedName("step_index") val stepIndex: Int,
    @SerializedName("total_steps") val totalSteps: Int,
    val assessment: AiWorkflowAssessmentDto = AiWorkflowAssessmentDto(),
    val metrics: AiWorkflowMetricsDto = AiWorkflowMetricsDto(),
    val accepted: Boolean,
    val stopped: Boolean,
    @SerializedName("next_token") val nextToken: String? = null,
    @SerializedName("next_step_index") val nextStepIndex: Int? = null,
    @SerializedName("stop_reason") val stopReason: String? = null,
    @SerializedName("working_size") val workingSize: List<Int> = emptyList(),
    val downscaled: Boolean = false
)

data class AiWorkflowLogEntry(
    val step: Int,
    val title: String,
    val toolName: String,
    val category: String,
    val verdict: String,
    val reason: String,
    val accepted: Boolean,
    val mse: Double?,
    val psnrDb: Double?
)

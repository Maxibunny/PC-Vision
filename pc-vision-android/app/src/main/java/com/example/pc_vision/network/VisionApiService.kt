package com.example.pc_vision.network

import okhttp3.MultipartBody
import okhttp3.RequestBody
import okhttp3.ResponseBody
import com.example.pc_vision.network.dto.MethodCatalogResponse
import retrofit2.http.PartMap
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.POST
import retrofit2.http.Part
import retrofit2.http.Path
import retrofit2.http.Streaming

interface VisionApiService {

    @GET("api/ai/neural/status/")
    suspend fun neuralStatus(): NeuralStatusDto

    @Multipart
    @POST("api/ai/neural/process/")
    suspend fun neuralProcess(
        @Part image: MultipartBody.Part,
        @Part("method_id") methodId: RequestBody,
        @Part("parameters") parameters: RequestBody
    ): NeuralProcessDto


    @Multipart
    @POST("api/ai/workflow/plan/")
    suspend fun workflowPlan(
        @Part image: MultipartBody.Part,
        @Part("prompt") prompt: RequestBody
    ): AiWorkflowPlanDto

    @Multipart
    @POST("api/ai/workflow/step/")
    suspend fun workflowStep(
        @Part image: MultipartBody.Part,
        @Part("plan_token") planToken: RequestBody
    ): AiWorkflowStepDto

    @Multipart
    @POST("api/ai/agent/plan/")
    suspend fun agentPlan(
        @Part image: MultipartBody.Part,
        @Part("prompt") prompt: RequestBody,
        @Part referenceImage: MultipartBody.Part? = null
    ): AiAgentPlanDto

    @Multipart
    @POST("api/ai/agent/execute/")
    suspend fun agentExecute(
        @Part image: MultipartBody.Part,
        @Part("plan_token") planToken: RequestBody,
        @Part referenceImage: MultipartBody.Part? = null
    ): AiAgentResultDto

    @GET("api/ai/status/")
    suspend fun aiStatus(): AiStatusDto

    @Multipart
    @POST("api/ai/chat/")
    suspend fun aiChat(
        @Part image: MultipartBody.Part,
        @Part("prompt") prompt: RequestBody,
        @Part("history") history: RequestBody,
        @Part referenceImage: MultipartBody.Part? = null
    ): AiResponseDto


    @Multipart
    @POST("api/batches/")
    suspend fun createServerBatch(
        @Part images: List<MultipartBody.Part>,
        @Part("method") method: RequestBody,
        @Part("parameters") parameters: RequestBody
    ): ServerBatchDto

    @GET("api/batches/{id}/")
    suspend fun serverBatch(@Path("id") id: String): ServerBatchDto

    @POST("api/batches/{id}/cancel/")
    suspend fun cancelServerBatch(@Path("id") id: String): ServerBatchDto

    @POST("api/batches/{id}/retry/")
    suspend fun retryServerBatch(@Path("id") id: String): ServerBatchDto

    @Streaming
    @GET("api/batches/{id}/download/")
    suspend fun downloadServerBatch(@Path("id") id: String): ResponseBody


    @GET("api/health/")
    suspend fun health(): ResponseBody

    @GET("api/methods/")
    suspend fun methods(): MethodCatalogResponse

    @Multipart
    @POST("api/process-image/")
    suspend fun processImageDynamic(
        @Part image: MultipartBody.Part,
        @Part referenceImage: MultipartBody.Part? = null,
        @PartMap fields: Map<String, @JvmSuppressWildcards RequestBody>
    ): ProcessImageResponse

    @Multipart
    @POST("api/process-image/")
    suspend fun processImage(
        @Part image: MultipartBody.Part,
        @Part("method") method: RequestBody,

        @Part("gamma") gamma: RequestBody? = null,
        @Part("radius") radius: RequestBody? = null,

        @Part("Rsrc") rsrc: RequestBody? = null,
        @Part("Rdst") rdst: RequestBody? = null,
        @Part("color_pairs") colorPairs: RequestBody? = null,
        @Part("strength") strength: RequestBody? = null,
        @Part("sigma") sigma: RequestBody? = null,

        @Part("gray_r_weight") grayRWeight: RequestBody? = null,
        @Part("gray_g_weight") grayGWeight: RequestBody? = null,
        @Part("gray_b_weight") grayBWeight: RequestBody? = null,
        @Part("gray_normalize") grayNormalize: RequestBody? = null,

        @Part("gray_mode") grayMode: RequestBody? = null,
        @Part("gray_invert") grayInvert: RequestBody? = null,

        @Part("contrast_mode") contrastMode: RequestBody? = null,
        @Part("contrast_per_channel") contrastPerChannel: RequestBody? = null,
        @Part("contrast_in_min") contrastInMin: RequestBody? = null,
        @Part("contrast_in_max") contrastInMax: RequestBody? = null,
        @Part("contrast_out_min") contrastOutMin: RequestBody? = null,
        @Part("contrast_out_max") contrastOutMax: RequestBody? = null,
        @Part("contrast_clip_low") contrastClipLow: RequestBody? = null,
        @Part("contrast_clip_high") contrastClipHigh: RequestBody? = null,
        @Part("contrast_invert") contrastInvert: RequestBody? = null,

        @Part("gamma_gain") gammaGain: RequestBody? = null,
        @Part("gamma_offset") gammaOffset: RequestBody? = null,
        @Part("gamma_channel") gammaChannel: RequestBody? = null,
        @Part("gamma_invert") gammaInvert: RequestBody? = null,

        @Part("gray_world_strength") grayWorldStrength: RequestBody? = null,
        @Part("gray_world_max_gain") grayWorldMaxGain: RequestBody? = null,
        @Part("gray_world_statistic") grayWorldStatistic: RequestBody? = null,
        @Part("gray_world_preserve_luminance") grayWorldPreserveLuminance: RequestBody? = null
    ): ProcessImageResponse
}
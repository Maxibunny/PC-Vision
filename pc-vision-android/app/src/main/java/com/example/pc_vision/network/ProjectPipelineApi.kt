package com.example.pc_vision.network

import com.google.gson.JsonElement
import com.google.gson.annotations.SerializedName
import okhttp3.MultipartBody
import okhttp3.RequestBody
import okhttp3.ResponseBody
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.Headers
import retrofit2.http.Multipart
import retrofit2.http.POST
import retrofit2.http.Part
import retrofit2.http.Path
import retrofit2.http.Streaming
import retrofit2.http.Query

/** S23: typed API contract for S24 screens. No changes to the existing S16 AI flow. */
data class ProjectVersionDto(
    val id: String,
    @SerializedName("parent_version_id") val parentVersionId: String?,
    @SerializedName("asset_id") val assetId: String,
    @SerializedName("method_id") val methodId: String,
    val parameters: Map<String, JsonElement>,
    @SerializedName("duration_ms") val durationMs: Long,
    val width: Int,
    val height: Int,
    @SerializedName("image_url") val imageUrl: String,
    @SerializedName("content_type") val contentType: String = "image/png",
    val sha256: String? = null
)

data class PhotoProjectDto(
    val id: String,
    val title: String,
    @SerializedName("current_version_id") val currentVersionId: String?,
    val versions: List<ProjectVersionDto>? = null
)

data class ProjectsDto(val projects: List<PhotoProjectDto>)

data class PipelineMethodDto(
    @SerializedName("method_id") val methodId: String,
    val parameters: Map<String, JsonElement> = emptyMap()
)

data class StartPipelineDto(
    @SerializedName("base_version_id") val baseVersionId: String? = null,
    val steps: List<PipelineMethodDto>,
    val prompt: String = "",
    @SerializedName("execution_backend") val executionBackend: String = "local"
)

data class PipelineStepDto(
    val position: Int,
    @SerializedName("method_id") val methodId: String,
    val parameters: Map<String, JsonElement>,
    val status: String,
    @SerializedName("input_version_id") val inputVersionId: String,
    @SerializedName("output_version") val outputVersion: ProjectVersionDto?,
    @SerializedName("execution_trace") val executionTrace: Map<String, JsonElement>? = null
)

data class PipelineRunDto(
    val id: String,
    @SerializedName("project_id") val projectId: String,
    @SerializedName("base_version_id") val baseVersionId: String,
    val prompt: String,
    val status: String,
    val error: String,
    val activated: Boolean,
    @SerializedName("execution_backend") val executionBackend: String? = null,
    val plan: List<PipelineMethodDto>,
    @SerializedName("completed_steps") val completedSteps: Int,
    @SerializedName("total_steps") val totalSteps: Int,
    @SerializedName("result_version_id") val resultVersionId: String?,
    val steps: List<PipelineStepDto>
)

data class PipelineRunsDto(val runs: List<PipelineRunDto>)
data class ActivateVersionDto(@SerializedName("version_id") val versionId: String)
data class ActiveVersionDto(@SerializedName("current_version_id") val currentVersionId: String)

interface ProjectPipelineApi {
    @GET("api/projects/")
    suspend fun projects(@Header("X-PCVision-Token") token: String? = null): ProjectsDto

    @Multipart
    @Headers("X-PCVision-Local: 1")
    @POST("api/projects/")
    suspend fun createProject(
        @Part image: MultipartBody.Part,
        @Part("title") title: RequestBody,
        @Header("X-PCVision-Token") token: String? = null
    ): PhotoProjectDto

    @GET("api/projects/{projectId}/")
    suspend fun project(@Path("projectId") projectId: String,
                        @Header("X-PCVision-Token") token: String? = null): PhotoProjectDto

    @Headers("X-PCVision-Local: 1")
    @POST("api/projects/{projectId}/runs/")
    suspend fun startRun(@Path("projectId") projectId: String, @Body request: StartPipelineDto,
                         @Header("X-PCVision-Token") token: String? = null): PipelineRunDto

    @GET("api/projects/{projectId}/runs/")
    suspend fun runs(@Path("projectId") projectId: String,
                     @Header("X-PCVision-Token") token: String? = null): PipelineRunsDto

    @GET("api/projects/{projectId}/runs/{runId}/")
    suspend fun run(@Path("projectId") projectId: String, @Path("runId") runId: String,
                    @Header("X-PCVision-Token") token: String? = null): PipelineRunDto

    @Headers("X-PCVision-Local: 1")
    @POST("api/projects/{projectId}/runs/{runId}/cancel/")
    suspend fun cancel(@Path("projectId") projectId: String, @Path("runId") runId: String,
                       @Header("X-PCVision-Token") token: String? = null): PipelineRunDto

    @Headers("X-PCVision-Local: 1")
    @POST("api/projects/{projectId}/activate/")
    suspend fun activate(@Path("projectId") projectId: String, @Body request: ActivateVersionDto,
                         @Header("X-PCVision-Token") token: String? = null): ActiveVersionDto

    @Streaming
    @GET("api/projects/{projectId}/versions/{versionId}/image/")
    suspend fun image(@Path("projectId") projectId: String, @Path("versionId") versionId: String,
                      @Header("X-PCVision-Token") token: String? = null,
                      @Query("preview") preview: Int? = null): ResponseBody
}

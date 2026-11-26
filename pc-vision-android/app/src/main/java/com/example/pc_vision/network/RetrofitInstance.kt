package com.example.pc_vision.network

import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

object RetrofitInstance {

    private const val BASE_URL = "http://10.0.2.2:8000/"

    private val logging = HttpLoggingInterceptor().apply {
        level = HttpLoggingInterceptor.Level.NONE // Не пишем фото и base64 в Logcat
    }

    private val client = OkHttpClient.Builder()
        .connectTimeout(5, TimeUnit.SECONDS)
        .readTimeout(45, TimeUnit.SECONDS) // OCR has a bounded 20 s engine timeout
        .writeTimeout(120, TimeUnit.SECONDS) // Up to 12 source photos in one upload
        .addInterceptor(logging)
        .build()

    // Local VLM can be slower than an ordinary CV operation. Keep the main API timeout intact.
    val aiApi: VisionApiService by lazy {
        Retrofit.Builder()
            .baseUrl(BASE_URL)
            .client(client.newBuilder().readTimeout(150, TimeUnit.SECONDS).build())
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(VisionApiService::class.java)
    }

    // S16: each step can include local VLM comparison (two images).
    // Separate longer timeout, leaving regular CV and S14/S15 timeouts unchanged.
    val workflowApi: VisionApiService by lazy {
        Retrofit.Builder()
            .baseUrl(BASE_URL)
            .client(client.newBuilder().readTimeout(360, TimeUnit.SECONDS).build())
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(VisionApiService::class.java)
    }

    // S23: persistent project and pipeline endpoints, consumed by S24 screens.
    val pipelineApi: ProjectPipelineApi by lazy {
        Retrofit.Builder()
            .baseUrl(BASE_URL)
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(ProjectPipelineApi::class.java)
    }

    val api: VisionApiService by lazy {
        Retrofit.Builder()
            .baseUrl(BASE_URL)
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(VisionApiService::class.java)
    }
}
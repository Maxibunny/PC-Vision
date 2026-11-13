package com.example.pc_vision.network

import com.google.gson.annotations.SerializedName

/** Persistent queue progress from Django. Never contains original image data. */
data class ServerBatchDto(
    val id: String,
    val method: String,
    val status: String,
    val total: Int,
    val finished: Int,
    val saved: Int,
    val failed: Int,
    val cancelled: Int,
    @SerializedName("cancel_requested") val cancelRequested: Boolean,
    val items: List<ServerBatchItemDto> = emptyList()
)

data class ServerBatchItemDto(
    val id: String,
    val index: Int,
    val name: String,
    val status: String,
    val error: String? = null
)

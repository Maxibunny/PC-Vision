package com.example.pc_vision.network

import com.google.gson.annotations.SerializedName

/** Structured pixel measurements, not physical units. */
data class ComponentMetrics(
    val count: Int = 0,
    @SerializedName("shown_count") val shownCount: Int = 0,
    @SerializedName("total_area_px") val totalAreaPx: Long = 0,
    @SerializedName("largest_area_px") val largestAreaPx: Long = 0
)

data class ProcessImageResponse(
    val original: String,
    val processed: String,
    val method: String,
    val metrics: ComponentMetrics? = null
)

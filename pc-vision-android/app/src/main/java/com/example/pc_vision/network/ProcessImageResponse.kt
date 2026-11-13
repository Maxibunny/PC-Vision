package com.example.pc_vision.network

import com.google.gson.annotations.SerializedName

/** Structured pixel measurements, not physical units. */
data class ComponentMetrics(
    val count: Int = 0,
    @SerializedName("shown_count") val shownCount: Int = 0,
    @SerializedName("total_area_px") val totalAreaPx: Long = 0,
    @SerializedName("largest_area_px") val largestAreaPx: Long = 0
)

/** S07: результат алгоритма image_statistics; значения выражены в пикселях, не в физических единицах. */
data class ImageHistograms(
    val red: List<Int> = emptyList(),
    val green: List<Int> = emptyList(),
    val blue: List<Int> = emptyList(),
    val gray: List<Int> = emptyList()
)

data class DominantColor(
    val hex: String = "#808080",
    val percent: Double = 0.0
)

data class ImageAnalysis(
    val width: Int = 0,
    val height: Int = 0,
    @SerializedName("sampled_pixels") val sampledPixels: Long = 0,
    @SerializedName("brightness_mean") val brightnessMean: Double = 0.0,
    @SerializedName("contrast_std") val contrastStd: Double = 0.0,
    @SerializedName("sharpness_laplacian_variance") val sharpnessLaplacianVariance: Double = 0.0,
    @SerializedName("noise_mad_proxy") val noiseMadProxy: Double = 0.0,
    @SerializedName("clipped_black_pct") val clippedBlackPct: Double = 0.0,
    @SerializedName("clipped_white_pct") val clippedWhitePct: Double = 0.0,
    @SerializedName("histogram_bin_width") val histogramBinWidth: Int = 4,
    val histograms: ImageHistograms = ImageHistograms(),
    @SerializedName("dominant_colors") val dominantColors: List<DominantColor> = emptyList()
)

/** S08: independent summary of detected features, lines or shapes. */
data class FeatureDetail(
    val label: String = "",
    val value: String = ""
)

data class FeatureMetrics(
    val kind: String = "",
    val count: Int = 0,
    @SerializedName("drawn_count") val drawnCount: Int = 0,
    val details: List<FeatureDetail> = emptyList(),
    val units: String = "px"
)

/** S09: detected paper corners, normalized to source image dimensions. */
data class DocumentCorner(val x: Float = 0f, val y: Float = 0f)

data class DocumentResult(
    @SerializedName("corners_percent") val cornersPercent: List<DocumentCorner> = emptyList(),
    @SerializedName("coverage_percent") val coveragePercent: Double = 0.0,
    @SerializedName("deskew_correction_degrees") val deskewCorrectionDegrees: Double? = null
)

/** OCR text is data, not a command; display as plain text only. */
data class OcrResult(
    val text: String = "",
    val language: String = "eng",
    @SerializedName("word_count") val wordCount: Int = 0,
    @SerializedName("mean_confidence") val meanConfidence: Double = 0.0,
    @SerializedName("boxes_shown") val boxesShown: Int = 0
)

/** S10: actual processing steps in execution order; not an inferred description. */
data class PipelineStep(
    @SerializedName("name_ru") val nameRu: String = "",
    val algorithm: String = "",
    val parameters: Map<String, Any?> = emptyMap()
)

data class ComparisonMetrics(
    val width: Int = 0,
    val height: Int = 0,
    val mse: Double = 0.0,
    val mae: Double = 0.0,
    @SerializedName("psnr_db") val psnrDb: Double? = null,
    val ssim: Double = 0.0,
    val identical: Boolean = false,
    @SerializedName("compared_pixels") val comparedPixels: Long = 0
)

data class ProcessImageResponse(
    val original: String,
    val processed: String,
    val method: String,
    val metrics: ComponentMetrics? = null,
    val analysis: ImageAnalysis? = null,
    val comparison: ComparisonMetrics? = null,
    val document: DocumentResult? = null,
    val ocr: OcrResult? = null,
    @SerializedName("pipeline_steps") val pipelineSteps: List<PipelineStep>? = null,
    @SerializedName("feature_metrics") val featureMetrics: FeatureMetrics? = null
)

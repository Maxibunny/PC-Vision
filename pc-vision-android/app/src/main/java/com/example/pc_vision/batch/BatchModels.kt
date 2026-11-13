package com.example.pc_vision.batch

import android.net.Uri

/** One independent source. The original image is never modified. */
enum class BatchStatus { QUEUED, RUNNING, SAVED, FAILED, CANCELLED }

data class BatchItem(
    val id: String,
    val title: String,
    val source: Uri,
    val status: BatchStatus = BatchStatus.QUEUED,
    val versionId: String? = null,
    val error: String? = null
)

/** Pure selection logic, also tested without Android. */
object BatchPlan {
    const val MAX_IMAGES = 12
    fun canEnqueue(total: Int, additional: Int): Boolean =
        total >= 0 && additional > 0 && total + additional <= MAX_IMAGES

    fun pendingForRetry(status: BatchStatus): Boolean =
        status == BatchStatus.FAILED || status == BatchStatus.CANCELLED

    fun isFinished(status: BatchStatus): Boolean =
        status == BatchStatus.SAVED || status == BatchStatus.FAILED || status == BatchStatus.CANCELLED

    fun zipName(position: Int, versionId: String, png: Boolean): String {
        require(position > 0 && Regex("[a-zA-Z0-9-]{1,80}").matches(versionId))
        return "results/result_${position.toString().padStart(2, '0')}_${versionId}.${if (png) "png" else "jpg"}"
    }
}

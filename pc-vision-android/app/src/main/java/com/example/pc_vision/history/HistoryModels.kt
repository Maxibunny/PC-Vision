package com.example.pc_vision.history

/** Immutable metadata. Original and result bytes are stored in private app files, not in JSON. */
data class HistoryVersion(
    val id: String,
    val sessionId: String,
    val parentId: String?,
    val createdAt: Long,
    val methodId: String,
    val title: String,
    val parameters: Map<String, String>,
    val sourceFile: String,
    val resultFile: String,
    val isPng: Boolean,
    val favorite: Boolean = false
)

data class SavedPreset(
    val id: String,
    val name: String,
    val methodId: String,
    val parameters: Map<String, String>,
    val createdAt: Long
)

/** A version graph: undo follows a parent; redo follows the newest surviving child. */
object HistoryNavigation {
    fun undoId(currentId: String?, versions: List<HistoryVersion>): String? =
        versions.firstOrNull { it.id == currentId }?.parentId

    fun redoId(currentId: String?, sessionId: String, versions: List<HistoryVersion>): String? =
        versions.filter { it.sessionId == sessionId && it.parentId == currentId }
            .maxWithOrNull(compareBy<HistoryVersion> { it.createdAt }.thenBy { it.id })?.id
}

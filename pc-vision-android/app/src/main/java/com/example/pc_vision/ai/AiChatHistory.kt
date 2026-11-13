package com.example.pc_vision.ai

/** Text-only turns; photos are always read from the currently selected image A. */
data class AiChatTurn(val role: String, val content: String)

/** A bounded history contract shared with Django S14. The current prompt is NOT included. */
object AiChatHistory {
    fun recent(turns: List<AiChatTurn>): List<AiChatTurn> = turns
        .asSequence()
        .filter { (it.role == "user" || it.role == "assistant") && it.content.isNotBlank() }
        .takeLastSafe(8)

    private fun <T> Sequence<T>.takeLastSafe(max: Int): List<T> = this.toList().takeLast(max)
}

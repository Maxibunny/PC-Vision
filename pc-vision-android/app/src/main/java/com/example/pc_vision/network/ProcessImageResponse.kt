package com.example.pc_vision.network

data class ProcessImageResponse(
    val original: String,
    val processed: String,
    val method: String
)
package com.example.pc_vision.ui.screens

import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Test

class PipelineFileCopyTest {
    @Test fun preservesBytesAtExactLimit() {
        val bytes = byteArrayOf(0, 1, 2, -1)
        val output = ByteArrayOutputStream()
        assertEquals(4L, copyBounded(ByteArrayInputStream(bytes), output, 4))
        assertArrayEquals(bytes, output.toByteArray())
    }
    @Test(expected = IllegalArgumentException::class) fun rejectsOversize() {
        copyBounded(ByteArrayInputStream(byteArrayOf(0, 1)), ByteArrayOutputStream(), 1)
    }
    @Test(expected = IllegalArgumentException::class) fun rejectsEmpty() {
        copyBounded(ByteArrayInputStream(byteArrayOf()), ByteArrayOutputStream(), 1)
    }
}

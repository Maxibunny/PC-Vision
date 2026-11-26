package com.example.pc_vision.ui.screens

import java.io.InputStream
import java.io.OutputStream

internal fun copyBounded(input: InputStream, output: OutputStream, limit: Long): Long {
    val buffer = ByteArray(64 * 1024)
    var count = 0L
    while (true) {
        val n = input.read(buffer)
        if (n < 0) break
        count += n
        require(count <= limit) { "Размер файла превышает допустимый предел" }
        output.write(buffer, 0, n)
    }
    require(count > 0) { "Пустой файл" }
    return count
}


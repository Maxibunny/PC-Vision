package com.example.pc_vision.ui.screens

import com.example.pc_vision.network.dto.MethodDto
import com.example.pc_vision.network.dto.ParameterDto
import com.google.gson.JsonPrimitive
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Проверки динамической формы без Android Emulator. */
class DynamicFormValidationTest {
    private fun number(key: String, min: Float, max: Float) = ParameterDto(
        key = key, nameRu = key, type = "float", default = JsonPrimitive(0),
        minValue = min, maxValue = max
    )

    @Test fun decimalCommaAndRangeAreSupported() {
        val method = MethodDto(methodId = "exposure_correction",
            parameters = listOf(number("exposure_ev", -3f, 3f)))
        assertTrue(formErrors(method, mapOf("exposure_ev" to "0,5")).isEmpty())
        assertFalse(formErrors(method, mapOf("exposure_ev" to "5")).isEmpty())
        assertFalse(formErrors(method, mapOf("exposure_ev" to "NaN")).isEmpty())
    }

    @Test fun levelsRejectInvertedBlackAndWhite() {
        val method = MethodDto(methodId = "levels_correction", parameters = listOf(
            number("black_point", 0f, 254f), number("white_point", 1f, 255f),
            number("output_black", 0f, 254f), number("output_white", 1f, 255f)
        ))
        assertFalse(formErrors(method, mapOf("black_point" to "200", "white_point" to "200")).isEmpty())
        assertTrue(formErrors(method, mapOf("black_point" to "20", "white_point" to "230",
            "output_black" to "0", "output_white" to "255")).isEmpty())
    }

    @Test fun enumIsRestrictedToServerProvidedValues() {
        val method = MethodDto(methodId = "levels_correction", parameters = listOf(
            ParameterDto(key = "mode", nameRu = "Режим", type = "enum",
                default = JsonPrimitive("luminance"), choices = listOf("luminance", "channels"))
        ))
        assertTrue(formErrors(method, mapOf("mode" to "channels")).isEmpty())
        assertFalse(formErrors(method, mapOf("mode" to "script")).isEmpty())
    }
}

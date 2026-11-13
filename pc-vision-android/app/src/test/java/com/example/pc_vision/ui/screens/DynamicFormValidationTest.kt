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

    @Test fun neutralWhiteBalanceRequiresStrictHex() {
        val method = MethodDto(methodId = "white_balance", parameters = listOf(
            ParameterDto(key = "neutral_hex", nameRu = "Опорный цвет", type = "string",
                default = JsonPrimitive("#808080"))
        ))
        assertTrue(formErrors(method, mapOf("neutral_hex" to "#AABBCC")).isEmpty())
        assertFalse(formErrors(method, mapOf("neutral_hex" to "AABBCC")).isEmpty())
        assertFalse(formErrors(method, mapOf("neutral_hex" to "#HHHHHH")).isEmpty())
    }

    @Test fun autoWhiteBalanceRequiresOrderedLumaThresholds() {
        val method = MethodDto(methodId = "auto_white_balance", parameters = listOf(
            number("min_luma", 0f, 254f), number("max_luma", 1f, 255f)
        ))
        assertTrue(formErrors(method, mapOf("min_luma" to "10", "max_luma" to "220")).isEmpty())
        assertFalse(formErrors(method, mapOf("min_luma" to "220", "max_luma" to "100")).isEmpty())
    }

    @Test fun fftBandRequiresOrderedCutoffs() {
        val method = MethodDto(methodId = "fft_band_pass", parameters = listOf(
            number("low_percent", 1f, 80f), number("high_percent", 2f, 100f)
        ))
        assertTrue(formErrors(method, mapOf("low_percent" to "5", "high_percent" to "35")).isEmpty())
        assertFalse(formErrors(method, mapOf("low_percent" to "50", "high_percent" to "20")).isEmpty())
        assertFalse(formErrors(method, mapOf("low_percent" to "30", "high_percent" to "30")).isEmpty())
    }

    @Test fun fftNotchRejectsCenterFrequency() {
        val method = MethodDto(methodId = "fft_notch_reject", parameters = listOf(
            number("frequency_x", -90f, 90f), number("frequency_y", -90f, 90f)
        ))
        assertTrue(formErrors(method, mapOf("frequency_x" to "35", "frequency_y" to "0")).isEmpty())
        assertFalse(formErrors(method, mapOf("frequency_x" to "0", "frequency_y" to "0")).isEmpty())
        assertFalse(formErrors(method, mapOf("frequency_x" to "3", "frequency_y" to "3")).isEmpty())
    }

    @Test fun s08HoughLineThresholdsAreOrdered() {
        val method = MethodDto(methodId = "hough_lines", parameters = listOf(
            number("canny_low", 0f, 254f), number("canny_high", 1f, 255f)
        ))
        assertTrue(formErrors(method, mapOf("canny_low" to "70", "canny_high" to "160")).isEmpty())
        assertFalse(formErrors(method, mapOf("canny_low" to "200", "canny_high" to "100")).isEmpty())
        assertFalse(formErrors(method, mapOf("canny_low" to "100", "canny_high" to "100")).isEmpty())
    }

    @Test fun s08HoughCircleRadiusRangeIsOrdered() {
        val method = MethodDto(methodId = "hough_circles", parameters = listOf(
            number("min_radius", 1f, 300f), number("max_radius", 2f, 500f)
        ))
        assertTrue(formErrors(method, mapOf("min_radius" to "5", "max_radius" to "80")).isEmpty())
        assertFalse(formErrors(method, mapOf("min_radius" to "80", "max_radius" to "5")).isEmpty())
    }

    @Test fun s08HarrisKernelMustBeSupportedSobelSize() {
        val method = MethodDto(methodId = "harris_corners", parameters = listOf(
            number("aperture_size", 3f, 7f)
        ))
        assertTrue(formErrors(method, mapOf("aperture_size" to "3")).isEmpty())
        assertFalse(formErrors(method, mapOf("aperture_size" to "4")).isEmpty())
    }

}

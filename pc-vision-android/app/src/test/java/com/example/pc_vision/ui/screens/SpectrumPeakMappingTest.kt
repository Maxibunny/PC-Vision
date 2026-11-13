package com.example.pc_vision.ui.screens

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** FFT-shift centre -> signed Nyquist-normalized frequencies for notch rejection. */
class SpectrumPeakMappingTest {
    @Test fun horizontalPositiveAndNegativePeaks() {
        assertEquals(Pair(35f, 0f), spectrumPeakToNotch(ImagePercentPoint(67.5f, 50f)))
        assertEquals(Pair(-35f, 0f), spectrumPeakToNotch(ImagePercentPoint(32.5f, 50f)))
    }

    @Test fun verticalPeakAndDiagonal() {
        assertEquals(Pair(0f, 35f), spectrumPeakToNotch(ImagePercentPoint(50f, 67.5f)))
        assertEquals(Pair(35f, -25f), spectrumPeakToNotch(ImagePercentPoint(67.5f, 37.5f)))
    }

    @Test fun invalidCenterOrExtremeEdgesAreRejected() {
        assertNull(spectrumPeakToNotch(ImagePercentPoint(50f, 50f)))
        assertNull(spectrumPeakToNotch(ImagePercentPoint(51f, 51f)))
        assertNull(spectrumPeakToNotch(ImagePercentPoint(0f, 50f)))
        assertNull(spectrumPeakToNotch(ImagePercentPoint(100f, 50f)))
        assertNull(spectrumPeakToNotch(ImagePercentPoint(Float.NaN, 50f)))
    }
}

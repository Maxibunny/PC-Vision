package com.example.pc_vision.ui.screens

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** Normalized coordinates must be independent of preview downsampling and letterboxing. */
class SegmentationGeometryMathTest {
    @Test fun landscapeWithLetterbox() {
        val center = imagePointFromTouch(150f, 150f, 300f, 300f, 1600, 800)!!
        assertEquals(50f, center.x, 0.0001f)
        assertEquals(50f, center.y, 0.0001f)
        assertNull(imagePointFromTouch(150f, 30f, 300f, 300f, 1600, 800))
        val corner = imagePointFromTouch(300f, 225f, 300f, 300f, 1600, 800)!!
        assertEquals(100f, corner.x, 0.0001f)
        assertEquals(100f, corner.y, 0.0001f)
    }

    @Test fun portraitWithSideMargins() {
        val center = imagePointFromTouch(150f, 150f, 300f, 300f, 800, 1600)!!
        assertEquals(50f, center.x, 0.0001f)
        assertEquals(50f, center.y, 0.0001f)
        assertNull(imagePointFromTouch(30f, 150f, 300f, 300f, 800, 1600))
    }

    @Test fun roundTripAfterDownsampling() {
        val point = ImagePercentPoint(17.3f, 82.7f)
        val screen = imagePointToView(point, 375f, 320f, 400, 300)
        val back = imagePointFromTouch(screen.first, screen.second, 375f, 320f, 400, 300)!!
        assertEquals(point.x, back.x, 0.0002f)
        assertEquals(point.y, back.y, 0.0002f)
        assertNull(imagePointFromTouch(20f, 20f, 0f, 0f, 10, 10))
    }
}

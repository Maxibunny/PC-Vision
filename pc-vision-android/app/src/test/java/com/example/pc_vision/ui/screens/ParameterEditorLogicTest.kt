package com.example.pc_vision.ui.screens

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ParameterEditorLogicTest {
    @Test fun `query finds Russian title and method key`() {
        assertTrue(matchesParameterQuery("яркость", "gamma", "Яркость", "", "Цвет", ""))
        assertTrue(matchesParameterQuery("GAMMA", "gamma_gain", "Усиление", "", "Цвет", ""))
        assertFalse(matchesParameterQuery("резкость", "gamma", "Гамма", "", "Цвет", ""))
    }

    @Test fun `numeric equivalent values are unchanged`() {
        assertFalse(hasModifiedValue("1,0", "1.00", "float"))
        assertTrue(hasModifiedValue("1.2", "1.0", "float"))
        assertFalse(hasModifiedValue("true", "true", "boolean"))
        assertTrue(hasModifiedValue("false", "true", "boolean"))
    }
}

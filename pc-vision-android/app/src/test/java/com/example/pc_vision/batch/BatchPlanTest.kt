package com.example.pc_vision.batch

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Pure queue contract, runnable as Android JVM unit tests without emulator. */
class BatchPlanTest {
    @Test fun maxBatchSize() {
        assertTrue(BatchPlan.canEnqueue(0, 12))
        assertTrue(BatchPlan.canEnqueue(9, 3))
        assertFalse(BatchPlan.canEnqueue(9, 4))
        assertFalse(BatchPlan.canEnqueue(0, 0))
        assertFalse(BatchPlan.canEnqueue(0, -1))
    }

    @Test fun retryDoesNotRequeueSuccesses() {
        assertTrue(BatchPlan.pendingForRetry(BatchStatus.CANCELLED))
        assertTrue(BatchPlan.pendingForRetry(BatchStatus.FAILED))
        assertFalse(BatchPlan.pendingForRetry(BatchStatus.SAVED))
        assertFalse(BatchPlan.pendingForRetry(BatchStatus.RUNNING))
        assertFalse(BatchPlan.pendingForRetry(BatchStatus.QUEUED))
    }

    @Test fun completionCountsAllTerminalStates() {
        assertTrue(BatchPlan.isFinished(BatchStatus.SAVED))
        assertTrue(BatchPlan.isFinished(BatchStatus.FAILED))
        assertTrue(BatchPlan.isFinished(BatchStatus.CANCELLED))
        assertFalse(BatchPlan.isFinished(BatchStatus.RUNNING))
    }

    @Test fun zipNamesAreSafeAndDeterministic() {
        assertEquals("results/result_02_abc-123.png", BatchPlan.zipName(2, "abc-123", true))
        assertEquals("results/result_10_abc-123.jpg", BatchPlan.zipName(10, "abc-123", false))
        assertTrue(runCatching { BatchPlan.zipName(1, "../escape", true) }.isFailure)
        assertTrue(runCatching { BatchPlan.zipName(0, "valid", false) }.isFailure)
    }
}

package com.matheussantos.solem.domain

import org.junit.Assert.*
import org.junit.Test

class WorkoutTimingTest {
    @Test fun delayedTicksAndPausedTime() {
        assertEquals(60000L, measuredMillis(0, 1000, 61000, true))
        assertEquals(60000L, measuredMillis(60000, 1000, 200000, false))
        assertEquals(75000L, measuredMillis(60000, 200000, 215000, true))
        assertEquals("00:01:15", clockText(75))
    }
    @Test fun gpsRoundsMinutesButKeepsSeconds() {
        assertEquals(0, workoutMinutes(0))
        assertEquals(1, workoutMinutes(1))
        assertEquals(1, workoutMinutes(60))
        assertEquals(3, workoutMinutes(125))
    }
    @Test fun stairsAcceptMinutesAndSecondsAndLegacyRecords() {
        assertEquals(218L, workoutSeconds(3,38))
        assertEquals(38L, workoutSeconds(0,38))
        val row = com.matheussantos.solem.data.model.TrainingRecord(1,"2026-12-11","13:14","Pernas","Subida Escada (Andares)", durationMinutes=4,
            extras=kotlinx.serialization.json.buildJsonObject { put("tempo_treino_segundos",kotlinx.serialization.json.JsonPrimitive(218)) })
        assertEquals(218L,row.workoutSeconds())
        assertEquals(180L,row.copy(durationMinutes=3,extras=kotlinx.serialization.json.JsonObject(emptyMap())).workoutSeconds())
    }
    @Test(expected = IllegalArgumentException::class) fun rejectsInvalidSeconds() { workoutSeconds(3,60) }
    @Test(expected = IllegalArgumentException::class) fun invalidDuration() { workoutMinutes(-1) }
}

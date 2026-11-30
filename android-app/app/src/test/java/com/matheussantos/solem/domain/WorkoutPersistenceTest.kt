package com.matheussantos.solem.domain

import com.matheussantos.solem.data.EntryDraftStore
import com.matheussantos.solem.data.WorkoutClockStore
import org.junit.Assert.*
import org.junit.Test

class WorkoutPersistenceTest {
    @Test fun unfinishedInputSurvivesNewStoreAndIncludesOriginalTime() {
        val prefs=MemoryPrefs()
        val form=EntryDraftStore(prefs,"training:new")
        form.initial("time","13:23")
        form.initial("exercise","Flexão")
        form.set("reps","10")
        form.set("load","7,5")
        form.set("withWeight","true")
        form.flush()
        val restored=EntryDraftStore(prefs,"training:new")
        assertEquals("10",restored.initial("reps","0"))
        assertEquals("13:23",restored.initial("time","14:55"))
        assertEquals("7,5",restored.initial("load","0"))
        assertEquals("true",restored.initial("withWeight","false"))
        assertEquals("0",EntryDraftStore(prefs,"training:edit:42").initial("reps","0"))
    }
    @Test fun successfulSaveClearsDraftAndDisposeDoesNotResurrectIt() {
        val prefs=MemoryPrefs();val form=EntryDraftStore(prefs,"form")
        form.set("reps","10");form.clear();form.flush()
        assertEquals("0",EntryDraftStore(prefs,"form").initial("reps","0"))
    }
    @Test fun clocksKeepTimeAcrossProcessLossAndNeverReadAnotherAccount() {
        val prefs=MemoryPrefs();val store=WorkoutClockStore(prefs,"account-a")
        store.setActiveOwner()
        val clock=PersistentClock(durationSeconds=60).start(1000,3,"alarm-a")
        assertTrue(store.save("flexao",clock))
        val restored=WorkoutClockStore(prefs,"account-a").read("flexao")!!.recovered(3)
        assertEquals(45000L,restored.elapsed(46000))
        assertFalse(restored.due(46000))
        assertTrue(restored.acceptsAlarm("alarm-a",61000,3))
        assertNull(WorkoutClockStore(prefs,"account-b").read("flexao"))
        assertFalse(WorkoutClockStore(prefs,"account-b").isActiveOwner())
    }
    @Test fun pauseAndResetInvalidateOldAlarmAndResumeUsesRemainingTime() {
        val clock=PersistentClock(durationSeconds=60).start(1000,3,"old")
        val paused=clock.pause(11000)
        assertFalse(paused.acceptsAlarm("old",61000,3))
        assertEquals(10000L,paused.elapsed(999000))
        val resumed=paused.start(100000,3,"new")
        assertFalse(resumed.acceptsAlarm("old",150000,3))
        assertTrue(resumed.acceptsAlarm("new",150000,3))
        assertFalse(resumed.reset().acceptsAlarm("new",150000,3))
        assertTrue(resumed.finish().complete)
        assertFalse(resumed.finish().running)
    }
    @Test fun rebootDoesNotReuseMonotonicTimeFromPreviousBoot() {
        val old=PersistentClock().start(1000,3,"token")
        assertFalse(old.recovered(4).running)
        assertFalse(old.acceptsAlarm("token",100000,4))
    }
    @Test fun failedClockWriteKeepsPreviousDeadline() {
        val prefs=MemoryPrefs();val store=WorkoutClockStore(prefs,"a")
        val old=PersistentClock(durationSeconds=60).start(1000,3,"token")
        store.save("clock",old);prefs.fail=true
        assertFalse(store.save("clock",old.reset()))
        assertEquals(old,store.read("clock"))
    }
}

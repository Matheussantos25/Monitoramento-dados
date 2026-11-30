package com.matheussantos.solem.domain

import kotlinx.serialization.Serializable

@Serializable data class PersistentClock(
    val durationSeconds: Int? = null,
    val accumulated: Long = 0,
    val started: Long = 0,
    val boot: Int = -1,
    val running: Boolean = false,
    val complete: Boolean = false,
    val token: String = ""
) {
    fun elapsed(now:Long):Long = measuredMillis(accumulated,started,now,running)
        .let { if(durationSeconds==null) it else it.coerceAtMost(durationSeconds*1000L) }
    fun recovered(currentBoot:Int):PersistentClock = if(running && boot!=currentBoot)
        copy(running=false,token="") else this
    fun start(now:Long,currentBoot:Int,newToken:String):PersistentClock {
        require(!complete && !running && (durationSeconds==null || durationSeconds>0))
        return copy(started=now,boot=currentBoot,running=true,token=newToken)
    }
    fun pause(now:Long)=copy(accumulated=elapsed(now),running=false,token="")
    fun due(now:Long)=running && durationSeconds!=null && elapsed(now)>=durationSeconds*1000L
    fun finish()=copy(accumulated=(durationSeconds ?: 0)*1000L,running=false,complete=true)
    fun reset()=PersistentClock(durationSeconds=durationSeconds)
    fun acceptsAlarm(candidate:String,now:Long,currentBoot:Int)=
        token==candidate && candidate.isNotBlank() && boot==currentBoot && due(now)
}

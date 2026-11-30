package com.matheussantos.solem.data

import android.content.Context
import android.content.SharedPreferences
import com.matheussantos.solem.domain.PersistentClock
import kotlinx.serialization.json.Json
import kotlinx.serialization.encodeToString

class WorkoutClockStore(private val prefs:SharedPreferences, val owner:String) {
    constructor(context:Context,owner:String):this(context.getSharedPreferences("solem_workout_clocks",Context.MODE_PRIVATE),owner)
    private val prefix="clock:"+privateKey(owner)+":"
    private val json=Json {ignoreUnknownKeys=true}
    fun read(key:String):PersistentClock? = if(owner.isBlank()) null else runCatching {
        json.decodeFromString<PersistentClock>(prefs.getString(prefix+key,null) ?: return null)
    }.getOrNull()
    fun save(key:String,state:PersistentClock):Boolean = owner.isNotBlank() &&
        prefs.edit().putString(prefix+key,json.encodeToString(state)).commit()
    fun clocks():Map<String,PersistentClock> = prefs.all.keys.filter {it.startsWith(prefix)}
        .mapNotNull {key->read(key.removePrefix(prefix))?.let {key.removePrefix(prefix) to it}}.toMap()
    fun isActiveOwner()=owner.isNotBlank() && prefs.getString("active_owner","")==owner
    fun activeOwner()=prefs.getString("active_owner","").orEmpty()
    fun setActiveOwner() {prefs.edit().putString("active_owner",owner).commit()}
}

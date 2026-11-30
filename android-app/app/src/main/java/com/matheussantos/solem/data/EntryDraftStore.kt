package com.matheussantos.solem.data

import android.content.Context
import android.content.SharedPreferences
import androidx.compose.runtime.*
import kotlinx.serialization.json.*
import java.security.MessageDigest

fun privateKey(value: String): String = MessageDigest.getInstance("SHA-256")
    .digest(value.toByteArray()).joinToString("") { "%02x".format(it) }

/** Local unfinished input, scoped to the account and form. Never inserts a record. */
class EntryDraftStore(private val prefs: SharedPreferences, val key: String) {
    constructor(context: Context, owner: String, form: String): this(
        context.getSharedPreferences("solem_entry_drafts_"+privateKey(owner), Context.MODE_PRIVATE), form)
    private val memory = runCatching {
        Json.parseToJsonElement(prefs.getString(key, "{}")!!).jsonObject.mapValues { it.value.jsonPrimitive.content }.toMutableMap()
    }.getOrDefault(mutableMapOf())
    private var dirty = false
    fun initial(field: String, fallback: String): String = memory.getOrPut(field) { fallback }
    fun set(field: String, value: String) {
        memory[field]=value; dirty=true
        prefs.edit().putString(key, encoded()).apply()
    }
    private fun encoded() = JsonObject(memory.mapValues { JsonPrimitive(it.value) }).toString()
    fun flush() { if(dirty && prefs.edit().putString(key,encoded()).commit()) dirty=false }
    fun clear() { prefs.edit().remove(key).commit(); dirty=false }
}

private class DraftValue<T>(initial: T, val persist: (T)->Unit): MutableState<T> {
    private val state=mutableStateOf(initial)
    override var value: T
        get()=state.value
        set(value) { if(value!=state.value) {persist(value);state.value=value} }
    override fun component1()=value
    override fun component2(): (T)->Unit = {value=it}
}
@Composable fun EntryDraftStore.text(field:String, fallback:()->String): MutableState<String> =
    remember(this,field) { DraftValue(initial(field,fallback())) {set(field,it)} }
@Composable fun EntryDraftStore.flag(field:String, fallback:()->Boolean): MutableState<Boolean> =
    remember(this,field) { DraftValue(initial(field,fallback().toString()).toBoolean()) {set(field,it.toString())} }
@Composable fun EntryDraftStore.optionalLong(field:String): MutableState<Long?> =
    remember(this,field) { DraftValue(initial(field,"").toLongOrNull()) {set(field,it?.toString().orEmpty())} }

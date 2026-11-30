package com.matheussantos.solem.domain
import android.content.SharedPreferences
internal class MemoryPrefs:SharedPreferences {
        val values=mutableMapOf<String,String?>()
        var fail=false
        override fun getString(key:String?,defValue:String?)=values[key] ?: defValue
        override fun contains(key:String?)=values.containsKey(key)
        override fun getAll():MutableMap<String,*> = values
        override fun edit():SharedPreferences.Editor=object:SharedPreferences.Editor {
            val pending=mutableMapOf<String,String?>();var clear=false
            override fun putString(key:String?,value:String?)=apply {pending[key!!]=value}
            override fun remove(key:String?)=apply {pending[key!!]=null}
            override fun clear()=apply {clear=true}
            override fun commit():Boolean {
                if(fail)return false
                if(clear)values.clear()
                pending.forEach {(key,value)->if(value==null)values.remove(key) else values[key]=value}
                return true
            }
            override fun apply() {commit()}
            override fun putStringSet(key:String?,values:MutableSet<String>?)=error("unused")
            override fun putInt(key:String?,value:Int)=error("unused")
            override fun putLong(key:String?,value:Long)=error("unused")
            override fun putFloat(key:String?,value:Float)=error("unused")
            override fun putBoolean(key:String?,value:Boolean)=error("unused")
        }
        override fun getStringSet(key:String?,defValues:MutableSet<String>?)=defValues
        override fun getInt(key:String?,defValue:Int)=defValue
        override fun getLong(key:String?,defValue:Long)=defValue
        override fun getFloat(key:String?,defValue:Float)=defValue
        override fun getBoolean(key:String?,defValue:Boolean)=defValue
        override fun registerOnSharedPreferenceChangeListener(listener:SharedPreferences.OnSharedPreferenceChangeListener?) {}
        override fun unregisterOnSharedPreferenceChangeListener(listener:SharedPreferences.OnSharedPreferenceChangeListener?) {}
    }

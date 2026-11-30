package com.matheussantos.solem.ui

import android.app.*
import android.content.*
import android.content.pm.ServiceInfo
import android.media.*
import android.net.Uri
import android.os.*
import android.provider.Settings
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import com.matheussantos.solem.MainActivity
import com.matheussantos.solem.data.WorkoutClockStore
import com.matheussantos.solem.domain.PersistentClock

object WorkoutAlarms {
    const val OWNER="owner"
    const val KEY="clock_key"
    const val TOKEN="token"
    fun boot(context:Context)=Settings.Global.getInt(context.contentResolver,Settings.Global.BOOT_COUNT,-1)
    fun allowed(context:Context)=Build.VERSION.SDK_INT<31 || context.getSystemService(AlarmManager::class.java).canScheduleExactAlarms()
    private fun pending(context:Context,owner:String,key:String,token:String=""):PendingIntent =
        PendingIntent.getBroadcast(context,0,Intent(context,WorkoutAlarmReceiver::class.java)
            .setAction("solem.workout.ALARM").setData(Uri.parse("solem-timer://alarm/"+Uri.encode(owner)+"/"+Uri.encode(key)))
            .putExtra(OWNER,owner).putExtra(KEY,key).putExtra(TOKEN,token),PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
    fun open(context:Context)=PendingIntent.getActivity(context,802,Intent(context,MainActivity::class.java)
        .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
    fun schedule(context:Context,owner:String,key:String,state:PersistentClock) {
        require(allowed(context)) {"Permita Alarmes e lembretes para tocar no horário em segundo plano."}
        val remaining=(state.durationSeconds!!*1000L-state.elapsed(SystemClock.elapsedRealtime())).coerceAtLeast(1)
        context.getSystemService(AlarmManager::class.java).setAlarmClock(
            AlarmManager.AlarmClockInfo(System.currentTimeMillis()+remaining,open(context)),pending(context,owner,key,state.token))
    }
    fun cancel(context:Context,owner:String,key:String) {
        context.getSystemService(AlarmManager::class.java).cancel(pending(context,owner,key))
    }
    fun owner(context:Context,newOwner:String) {
        val store=WorkoutClockStore(context,newOwner)
        val old=store.activeOwner()
        if(old!=newOwner && old.isNotBlank()) {
            val previous=WorkoutClockStore(context,old)
            previous.clocks().forEach {(key,value)->
                cancel(context,old,key)
                if(value.running) previous.save(key,value.pause(SystemClock.elapsedRealtime()))
            }
            context.stopService(Intent(context,WorkoutAlarmService::class.java))
        }
        store.setActiveOwner()
    }
    fun stopSound(context:Context) {context.stopService(Intent(context,WorkoutAlarmService::class.java))}
}

class WorkoutAlarmReceiver:BroadcastReceiver() {
    override fun onReceive(context:Context,intent:Intent) {
        val owner=intent.getStringExtra(WorkoutAlarms.OWNER).orEmpty()
        val key=intent.getStringExtra(WorkoutAlarms.KEY).orEmpty()
        val token=intent.getStringExtra(WorkoutAlarms.TOKEN).orEmpty()
        val store=WorkoutClockStore(context,owner)
        val state=store.read(key) ?: return
        if(!store.isActiveOwner() || !state.running || state.token!=token || state.boot!=WorkoutAlarms.boot(context)) return
        // A wall-clock adjustment can deliver AlarmClock early: re-arm the remaining elapsed time.
        if(!state.due(SystemClock.elapsedRealtime())) {
            runCatching {WorkoutAlarms.schedule(context,owner,key,state)}
            return
        }
        ContextCompat.startForegroundService(context,Intent(context,WorkoutAlarmService::class.java)
            .putExtra(WorkoutAlarms.OWNER,owner).putExtra(WorkoutAlarms.KEY,key).putExtra(WorkoutAlarms.TOKEN,token))
    }
}

/** Audio lives outside Compose. Exact user-set alarms may start this service in the background. */
class WorkoutAlarmService:Service() {
    private var activeToken=""
    private var fallbackTone:ToneGenerator?=null
    private var player:MediaPlayer?=null
    private var focus:AudioFocusRequest?=null
    private val handler=Handler(Looper.getMainLooper())
    private var wake:PowerManager.WakeLock?=null
    override fun onBind(intent:Intent?)=null
    override fun onStartCommand(intent:Intent?,flags:Int,startId:Int):Int {
        if(intent?.action=="STOP") {stopSelf();return START_NOT_STICKY}
        val owner=intent?.getStringExtra(WorkoutAlarms.OWNER).orEmpty()
        val key=intent?.getStringExtra(WorkoutAlarms.KEY).orEmpty()
        val token=intent?.getStringExtra(WorkoutAlarms.TOKEN).orEmpty()
        if(token.isNotBlank() && token==activeToken) return START_NOT_STICKY
        val store=WorkoutClockStore(this,owner)
        val state=store.read(key)
        if(!store.isActiveOwner() || state==null || !state.acceptsAlarm(token,SystemClock.elapsedRealtime(),WorkoutAlarms.boot(this))) {
            stopSelf();return START_NOT_STICKY
        }
        val manager=getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(NotificationChannel("solem_workout_alarm","Alarme de descanso",NotificationManager.IMPORTANCE_HIGH).apply {
            description="Fim do temporizador de treino";setSound(null,null)
        })
        val stop=PendingIntent.getService(this,803,Intent(this,WorkoutAlarmService::class.java).setAction("STOP"),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val notification=NotificationCompat.Builder(this,"solem_workout_alarm")
            .setSmallIcon(android.R.drawable.ic_lock_idle_alarm).setContentTitle("Solem · tempo concluído")
            .setContentText("Seu descanso terminou. Toque em Parar alarme para silenciar.")
            .setContentIntent(WorkoutAlarms.open(this)).setCategory(NotificationCompat.CATEGORY_ALARM)
            .setPriority(NotificationCompat.PRIORITY_MAX).setOngoing(true).setSilent(true)
            .addAction(android.R.drawable.ic_media_pause,"Parar alarme",stop).build()
        if(Build.VERSION.SDK_INT>=29) startForeground(802,notification,ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK)
        else startForeground(802,notification)
        if(!store.save(key,state.finish())) {stopSelf();return START_NOT_STICKY}
        releaseAudio()
        activeToken=token
        handler.removeCallbacksAndMessages(null)
        wake=getSystemService(PowerManager::class.java).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"Solem:workoutAlarm").apply {acquire(65000)}
        val attributes=AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build()
        val audio=getSystemService(AudioManager::class.java)
        focus=AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT).setAudioAttributes(attributes)
            .setOnAudioFocusChangeListener {change -> if(change==AudioManager.AUDIOFOCUS_LOSS) stopSelf()}.build()
        audio.requestAudioFocus(focus!!)
        val uri=RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM) ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
        runCatching {
            val audioPlayer=MediaPlayer()
            player=audioPlayer
            audioPlayer.setAudioAttributes(attributes)
            audioPlayer.setDataSource(this,uri)
            audioPlayer.isLooping=true
            audioPlayer.prepare();audioPlayer.start()
        }.onFailure {
            player?.release();player=null
            fallbackTone=runCatching {ToneGenerator(AudioManager.STREAM_ALARM,100)}.getOrNull()
            handler.post(object:Runnable {
                override fun run() {
                    fallbackTone?.startTone(ToneGenerator.TONE_CDMA_ALERT_CALL_GUARD,700)
                    handler.postDelayed(this,1500)
                }
            })
        }
        handler.postDelayed({stopSelf()},60000)
        return START_NOT_STICKY
    }
    private fun releaseAudio() {
        player?.release();player=null
        fallbackTone?.release();fallbackTone=null
        focus?.let {getSystemService(AudioManager::class.java).abandonAudioFocusRequest(it)};focus=null
        wake?.let {if(it.isHeld) it.release()};wake=null
    }
    override fun onDestroy() {handler.removeCallbacksAndMessages(null);releaseAudio();stopForeground(STOP_FOREGROUND_REMOVE);super.onDestroy()}
}

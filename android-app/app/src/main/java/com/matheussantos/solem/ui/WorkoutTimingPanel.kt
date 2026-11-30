package com.matheussantos.solem.ui

import android.Manifest
import android.app.NotificationManager
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.SystemClock
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.repeatOnLifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.matheussantos.solem.data.*
import com.matheussantos.solem.domain.*
import kotlinx.coroutines.delay
import java.util.UUID

@Composable fun WorkoutTimingPanel(exercise:String,restSeconds:Int?,onTime:((Long)->Unit)?,scopeKey:String="workout") {
    val context=LocalContext.current
    val account=LocalGpsAccount.current
    val settings=remember(account,scopeKey,exercise) {EntryDraftStore(context,account,"clock-settings:$scopeKey:$exercise")}
    var customSeconds by settings.text("duration") {"60"}
    key(account,scopeKey,exercise) {
        Panel("Medir tempos") {
            ExerciseClock("Cronômetro da atividade",null,onTime,scopeKey+":"+exercise+":stopwatch")
            HorizontalDivider()
            if(restSeconds==null) Field("Temporizador (segundos)",customSeconds,true) {customSeconds=it}
            else Text("Descanso entre séries: $restSeconds s.",style=MaterialTheme.typography.bodySmall)
            val total=restSeconds ?: (customSeconds.toIntOrNull() ?: 0).coerceIn(0,86400)
            ExerciseClock("Contagem regressiva",total,null,scopeKey+":"+exercise+":countdown")
            Text("Pode abrir outro app: o tempo continua. O treino só é registrado ao salvar.",style=MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable internal fun ExerciseClock(title:String,totalSeconds:Int?,onTime:((Long)->Unit)?,key:String) {
    val context=LocalContext.current
    val account=LocalGpsAccount.current
    val store=remember(account) {WorkoutClockStore(context,account)}
    var clock by remember(account,key) {mutableStateOf((store.read(key) ?: PersistentClock(durationSeconds=totalSeconds)).recovered(WorkoutAlarms.boot(context)))}
    var tick by remember {mutableLongStateOf(SystemClock.elapsedRealtime())}
    var error by remember {mutableStateOf<String?>(null)}
    var exactAllowed by remember {mutableStateOf(WorkoutAlarms.allowed(context))}
    var notificationsAllowed by remember {mutableStateOf(context.getSystemService(NotificationManager::class.java).areNotificationsEnabled())}
    val notifications=rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {
        notificationsAllowed=it
        error=if(it) "Permissão concedida. Toque em Iniciar." else "Permita notificações para controlar o alarme fora do app."
    }
    val lifecycle=LocalLifecycleOwner.current.lifecycle
    DisposableEffect(lifecycle) {
        val observer=LifecycleEventObserver {_,event->if(event==Lifecycle.Event.ON_RESUME) {
            tick=SystemClock.elapsedRealtime()
            exactAllowed=WorkoutAlarms.allowed(context)
            notificationsAllowed=context.getSystemService(NotificationManager::class.java).areNotificationsEnabled()
            clock=(store.read(key) ?: clock).recovered(WorkoutAlarms.boot(context))
        }}
        lifecycle.addObserver(observer)
        onDispose {lifecycle.removeObserver(observer)}
    }
    fun update(value:PersistentClock):Boolean {
        if(!store.save(key,value)) {error="Não foi possível guardar o relógio. Tente novamente.";return false}
        clock=value;error=null;return true
    }
    LaunchedEffect(totalSeconds,clock.running,clock.complete) {
        if(clock.durationSeconds!=totalSeconds && !clock.running && !clock.complete) {
            WorkoutAlarms.cancel(context,account,key)
            update(PersistentClock(durationSeconds=totalSeconds))
        }
    }
    LaunchedEffect(account,key,lifecycle) {
        lifecycle.repeatOnLifecycle(Lifecycle.State.STARTED) {
            while(true) {
                tick=SystemClock.elapsedRealtime()
                store.read(key)?.recovered(WorkoutAlarms.boot(context))?.let {if(it!=clock)clock=it}
                delay(200)
            }
        }
    }
    val used=clock.elapsed(tick)
    val seconds=clock.durationSeconds?.let {((it*1000L-used).coerceAtLeast(0)+999)/1000} ?: (used/1000)
    Text(title,style=MaterialTheme.typography.titleSmall)
    Text(clockText(seconds),style=MaterialTheme.typography.displaySmall)
    Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
        Button(onClick={
            val now=SystemClock.elapsedRealtime()
            if(clock.running) {
                if(update(clock.pause(now))) WorkoutAlarms.cancel(context,account,key)
            } else {
                if(totalSeconds!=null) {
                    exactAllowed=WorkoutAlarms.allowed(context)
                    notificationsAllowed=context.getSystemService(NotificationManager::class.java).areNotificationsEnabled()
                    if(!exactAllowed) {error="Ative Alarmes e lembretes abaixo e volte para iniciar.";return@Button}
                    if(!notificationsAllowed) {
                        if(Build.VERSION.SDK_INT>=33 && ContextCompat.checkSelfPermission(context,Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED)
                            notifications.launch(Manifest.permission.POST_NOTIFICATIONS)
                        else error="Ative as notificações do Solem para controlar o alarme."
                        return@Button
                    }
                }
                val before=clock
                val next=clock.start(now,WorkoutAlarms.boot(context),UUID.randomUUID().toString())
                if(update(next) && totalSeconds!=null) {
                    try {WorkoutAlarms.schedule(context,account,key,next)}
                    catch(_:Exception) {WorkoutAlarms.cancel(context,account,key);update(before);error="Não foi possível agendar o alarme. Confira Alarmes e lembretes."}
                }
                tick=now
            }
        },enabled=!clock.complete && (totalSeconds==null || totalSeconds>0)) {Text(if(clock.running) "Pausar" else "Iniciar")}
        OutlinedButton(onClick={
            if(update(PersistentClock(durationSeconds=totalSeconds))) {
                WorkoutAlarms.cancel(context,account,key)
                if(totalSeconds!=null)WorkoutAlarms.stopSound(context)
            }
        }) {Text(if(totalSeconds==null) "Zerar" else "Reiniciar")}
    }
    if(onTime!=null) OutlinedButton(onClick={onTime(clock.accumulated/1000)},enabled=!clock.running && clock.accumulated in 1000..86400000) {Text("Usar tempo no registro")}
    if(clock.complete) {
        Text("Tempo concluído!",color=MaterialTheme.colorScheme.primary)
        TextButton({WorkoutAlarms.stopSound(context)}) {Text("Parar alarme")}
    }
    if(totalSeconds!=null) {
        if(clock.running && totalSeconds!=clock.durationSeconds) Text("O alarme em andamento mantém a duração inicial. Reinicie para usar o novo descanso.",style=MaterialTheme.typography.bodySmall)
        if(!exactAllowed && Build.VERSION.SDK_INT>=31) OutlinedButton({
            context.startActivity(Intent(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM,Uri.parse("package:"+context.packageName)))
        }) {Text("Permitir alarmes e lembretes")}
        if(!notificationsAllowed) TextButton({
            context.startActivity(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE,context.packageName))
        }) {Text("Configurar notificações")}
        Text("Toca por até 1 minuto no volume de alarme do celular, mesmo em outro app. O modo Não perturbe segue suas configurações.",style=MaterialTheme.typography.bodySmall)
        TextButton({context.startActivity(Intent(Settings.ACTION_SOUND_SETTINGS))}) {Text("Ajustar volume do alarme")}
    }
    error?.let {Text(it,color=MaterialTheme.colorScheme.error)}
}

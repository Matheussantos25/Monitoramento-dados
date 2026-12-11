package com.matheussantos.solem.ui

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.matheussantos.solem.data.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.matheussantos.solem.data.model.*
import com.matheussantos.solem.domain.*
import kotlinx.serialization.json.*
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneOffset

@Composable fun EntryScreen(
    type: String, catalog: Catalog, rows: List<TrainingRecord>, existing: TrainingRecord? = null,
    busy: Boolean = false, save: (Long?, TrainingMutation, () -> Unit) -> Unit,
    batch: (List<TrainingMutation>, () -> Unit) -> Unit = { _, _ -> }, embedded: Boolean = false,
    initialDate: String = today().toString(), initialExercise: String? = null
) {
    val context=LocalContext.current
    val walkState by WalkLocationService.state.collectAsStateWithLifecycle()
    val account=LocalGpsAccount.current
    val formKey="$type:${existing?.id ?: "new"}:${initialExercise.orEmpty()}"
    val draft=remember(account,formKey) {EntryDraftStore(context,account,formKey)}
    val lifecycle=LocalLifecycleOwner.current.lifecycle
    DisposableEffect(draft,lifecycle) {
        val observer=LifecycleEventObserver { _,event -> if(event==Lifecycle.Event.ON_STOP) draft.flush() }
        lifecycle.addObserver(observer)
        onDispose {lifecycle.removeObserver(observer);draft.flush()}
    }
    var date by draft.text("date") { existing?.data ?: initialDate }
    var time by draft.text("time") { existing?.horario ?: LocalTime.now(ZoneOffset.ofHours(-3)).withNano(0).toString() }
    var exercise by draft.text("exercise") { existing?.exercicio ?: initialExercise?.takeIf { it in catalog.exercises } ?: catalog.exercises.first() }
    var series by draft.text("series") { (existing?.series ?: 1).toString() }
    var reps by draft.text("reps") { (existing?.repeticoes ?: 0).toString() }
    var load by draft.text("load") { (existing?.loadKg ?: 0.0).toString() }
    var withWeight by draft.flag("withWeight") { (existing?.loadKg ?: 0.0) > 0.0 }
    var duration by draft.text("duration") { (if(existing?.exercicio=="Subida Escada (Andares)") existing.workoutSeconds()/60 else existing?.durationMinutes ?: 0).toString() }
    var durationRemainder by draft.text("durationSeconds") { (if(existing?.exercicio=="Subida Escada (Andares)") existing.workoutSeconds()%60 else 0).toString() }
    var distance by draft.text("distance") { (existing?.distanceKm ?: 0.0).toString() }
    var rest by draft.text("rest") { (existing?.restSeconds ?: 60).toString() }
    var measuredSeconds by draft.optionalLong("measuredSeconds")
    var timingSource by draft.text("timingSource") { "" }
    var iso by draft.text("iso") { existing?.extra("isometria_segundos")?.ifBlank { "0" } ?: "0" }
    var mood by draft.text("mood") { existing?.extra("humor")?.ifBlank { "Normal" } ?: "Normal" }
    var rounds by draft.text("rounds") { "5" }
    var format by draft.text("format") { "Exercício isolado" }
    var healthy by draft.text("healthy") { existing?.healthyFood.orEmpty() }
    var junk by draft.text("junk") { existing?.junkFood.orEmpty() }
    var mealType by draft.text("mealType") { existing?.extra("tipo_refeicao")?.ifBlank { "Almoço" } ?: "Almoço" }
    var weight by draft.text("weight") { (existing?.bodyWeight ?: 0.0).toString() }
    var session by draft.text("session") { when {
        existing?.extra("tipo_sessao") == "Leitura / Prática" -> "Leitura / Prática"
        existing?.extra("fonte_questoes") == "Anki" || existing?.exercicio in catalog.decks -> "Revisão (Anki)"
        (existing?.number("tempo_video") ?: 0.0) > 0 && (existing?.number("q_certas") ?: 0.0) + (existing?.number("q_erradas") ?: 0.0) == 0.0 -> "Vídeo aula"
        else -> "Questões"
    } }
    var subject by draft.text("subject") { existing?.exercicio ?: nextSubject(rows, catalog) }
    var topics by draft.text("topics") { existing?.extra("topico_edital").orEmpty() }
    var correct by draft.text("correct") { existing?.extra("q_certas")?.ifBlank { "0" } ?: "0" }
    var wrong by draft.text("wrong") { existing?.extra("q_erradas")?.ifBlank { "0" } ?: "0" }
    var video by draft.text("video") { existing?.extra("tempo_video")?.ifBlank { "0" } ?: "0" }
    var source by draft.text("source") { existing?.extra("fonte_questoes")?.ifBlank { catalog.sources.first() } ?: catalog.sources.first() }
    var error by remember { mutableStateOf<String?>(null) }
    var success by remember { mutableStateOf(false) }
    var showWhen by rememberSaveable { mutableStateOf(false) }
    val imported = existing?.extra("origem_importacao") == "simulado_json"
    val done = { draft.clear(); success = true; error = null }
    val fields: @Composable ColumnScope.() -> Unit = {
        if(type == "Treino") {
            if(existing == null) WorkoutMediaPanel()
            Text("Rascunho guardado neste aparelho. Só entra no histórico ao salvar.", style=MaterialTheme.typography.bodySmall)
            AssistChip(onClick={showWhen=!showWhen},label={Text("${if(date==today().toString()) "Hoje" else date} · ${time.take(5)} · alterar horário")})
        }
        if(type != "Treino" || showWhen) {
            Row(horizontalArrangement=Arrangement.spacedBy(10.dp)) {
                Box(Modifier.weight(1f)) {Field("Data (AAAA-MM-DD)", date) { date = it; success = false }}
                Box(Modifier.weight(1f)) {Field("Horário (HH:MM:SS)", time) { time = it; success = false }}
            }
        }
        if (imported) Text("Registro de simulado: a edição aqui preserva resultados, tópicos e tempos exatos. É possível ajustar data e horário.")
        else when(type) {
            "Treino" -> {
                Text(suggestTraining(rows), color = MaterialTheme.colorScheme.onSurfaceVariant,style=MaterialTheme.typography.bodySmall)
                if (existing == null) Choice("Formato", format, listOf("Exercício isolado", "Circuito AMRAP 20 min")) {
                    if (WalkLocationService.state.value.active) error = "Pare o GPS antes de mudar o formato do treino."
                    else format = it
                }
                if (format.startsWith("Circuito")) {
                    Text("1 round = 5 barras + 10 flexões + 15 agachamentos")
                    ExerciseClock("Circuito · 20 minutos",1200,null,"$formKey:circuit:countdown")
                    Field("Rounds completos", rounds, true) { rounds = it }
                } else {
                    key(date,existing?.id) {VoiceInput("Agachamento, 3 séries de 20, descanso de 60 segundos.",busy || walkState.active,
                        parse={text->parseWorkoutVoice(text,catalog.exercises,exercise).also {draft->
                            require(draft.values.keys.all {it in catalog.workoutFields(draft.exercise)}) {"Há medidas que não pertencem a este exercício. Confira exercício, duração e repetições."}
                        }}, apply={draft->
                            if(exercise!=draft.exercise){series="1";reps="0";load="0";withWeight=false;duration="0";durationRemainder="0";distance="0";rest="60";iso="0";measuredSeconds=null}
                            exercise=draft.exercise
                            draft.values.forEach {(field,value)-> when(field){
                                "series"->series=value.toInt().toString(); "repeticoes"->reps=value.toInt().toString()
                                "carga_kg"->{load=value.toString();withWeight=value>0}; "descanso_seg"->rest=value.toInt().toString()
                                "duracao_min"->{duration=value.toInt().toString();durationRemainder="0";measuredSeconds=null}
                                "distancia_km"->distance=value.toString(); "isometria_segundos"->iso=value.toInt().toString()
                            }}
                            success=false
                        })}
                    Choice("Exercício", exercise, catalog.exercises + listOfNotNull(existing?.exercicio)) {
                        if (WalkLocationService.state.value.active) error = "Pare o GPS antes de trocar o exercício."
                        else if (exercise != it) {
                            exercise = it
                            series = "1"; reps = "0"; load = "0"; withWeight=false; duration = "0"
                            durationRemainder = "0"; distance = "0"; rest = "60"; iso = "0"; measuredSeconds = null
                        }
                    }
                    ExerciseGuide(exercise)
                    val workoutFields = catalog.workoutFields(exercise)
                    val stats = trainingMeasureSnapshot(rows, exercise, workoutFields)
                    if (existing == null && stats != null) {
                        Panel("Seu histórico · $exercise") {
                            fun measured(value: Double) = if (stats.unit == "km") "%.2f km".format(value)
                                else "%.1f %s".format(value, stats.unit)
                            Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(12.dp)) {
                                Column(Modifier.weight(1f)) {
                                    Text("Último treino",style=MaterialTheme.typography.labelMedium,color=MaterialTheme.colorScheme.onSurfaceVariant)
                                    Text(measured(stats.last),style=MaterialTheme.typography.titleLarge)
                                    Text(stats.lastDay,style=MaterialTheme.typography.labelSmall)
                                }
                                Column(Modifier.weight(1f)) {
                                    Text("Seu recorde",style=MaterialTheme.typography.labelMedium,color=MaterialTheme.colorScheme.onSurfaceVariant)
                                    Text(measured(stats.record),style=MaterialTheme.typography.titleLarge,color=MaterialTheme.colorScheme.primary)
                                    Text("Em um registro",style=MaterialTheme.typography.labelSmall)
                                }
                            }
                            Text("Média do exercício: ${formatOneDecimal(stats.meanPerDay)} ${stats.unit} por dia treinado · ${stats.days} dias")
                            categorySnapshot(rows, catalog.group(exercise))?.let { category ->
                                if (stats.unit == "rep") Text("Categoria ${catalog.group(exercise)}: %.1f rep por dia · %d dias".format(category.meanRepsPerDay,category.days))
                            }
                            Text("Aumente o esforço apenas com boa técnica e recuperação.", color=MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                    if ("series" in workoutFields) Field("Séries", series, true) { series = it }
                    if ("repeticoes" in workoutFields) Field(when (exercise) {
                        "Subida Escada (Andares)" -> "Andares percorridos"
                        "Prancha", "L-Sit", "Handstand (Parada de Mãos)" -> "Tentativas / repetições"
                        else -> "Repetições totais"
                    }, reps, true) { reps = it }
                    if (catalog.optionalWorkoutLoad(exercise)) {
                        Choice("Peso no exercício", if(withWeight) "Com peso" else "Normal (sem peso extra)", listOf("Normal (sem peso extra)", "Com peso")) {
                            withWeight=it=="Com peso";success=false;error=null
                        }
                        if(withWeight) {
                            Text("Informe somente a carga adicionada. Não inclua seu peso corporal.",style=MaterialTheme.typography.bodySmall)
                            Field("Peso extra (kg)", load, true) { load=it;success=false }
                        }
                    } else if ("carga_kg" in workoutFields) Field("Carga (kg)", load, true) { load = it }
                    if ("isometria_segundos" in workoutFields) Field("Tempo sustentado (seg)", iso, true) { iso = it }
                    if ("descanso_seg" in workoutFields) Field("Descanso entre séries (seg)", rest, true) { rest = it }
                    WorkoutTimingPanel(exercise, if ("descanso_seg" in workoutFields) (rest.toIntOrNull() ?: 0).coerceIn(0, 86400) else null,
                        if ("duracao_min" in workoutFields || "isometria_segundos" in workoutFields) { seconds ->
                            if ("duracao_min" in workoutFields) {
                                duration = (if(exercise=="Subida Escada (Andares)") seconds/60 else workoutMinutes(seconds)).toString()
                                durationRemainder = (seconds%60).toString(); measuredSeconds = seconds; timingSource = "timer"
                            }
                            else iso = seconds.toString()
                        } else null, scopeKey=formKey)
                    if ("duracao_min" in workoutFields) {
                        Field(if(exercise=="Subida Escada (Andares)") "Duração — minutos" else "Duração (min)", duration, true) { duration = it; measuredSeconds = null }
                        if(exercise=="Subida Escada (Andares)") Field("Duração — segundos (0–59)",durationRemainder,true) {durationRemainder=it;measuredSeconds=null}
                    }
                    if ("distancia_km" in workoutFields) Field("Distância (km)", distance, true) { distance = it }
                    if (exercise in listOf("Caminhada", "Corrida")) GpsDistanceTracker(
                        exercise = exercise,
                        onDistance = { km -> distance = "%.3f".format(java.util.Locale.US, km) },
                        onFinished = { km, seconds ->
                            distance = "%.3f".format(java.util.Locale.US, km)
                            val bounded = seconds.coerceIn(0, 86400)
                            duration = workoutMinutes(bounded).toString(); measuredSeconds = bounded; timingSource = "gps"
                        })
                    if(exercise!="Subida Escada (Andares)") measuredSeconds?.let { Text("Tempo medido: ${clockText(it)}. Minutos arredondados para cima; segundos exatos preservados ao salvar sem alterar a duração.", style = MaterialTheme.typography.bodySmall) }
                }
                Choice("Estado mental", mood, listOf("Normal", "Motivado", "Desmotivado")) { mood = it }
            }
            "Alimentação" -> {
                Choice("Tipo de refeição", mealType, listOf("Café da manhã", "Lanche da manhã", "Almoço", "Lanche da tarde", "Jantar", "Ceia", "Outra")) { mealType = it }
                MultiChoice("Alimentos saudáveis", healthy.split(",").map { it.trim() }.filter { it.isNotBlank() }, catalog.list("ALIMENTOS_SAUDAVEIS").sorted()) { healthy = it.joinToString(", ") }
                Field("Saudáveis — inclua outros separados por vírgula", healthy) { healthy = it }
                MultiChoice("Besteiras / alimentos ocasionais", junk.split(",").map { it.trim() }.filter { it.isNotBlank() }, catalog.list("ALIMENTOS_BESTEIROL").sorted()) { junk = it.joinToString(", ") }
                Field("Outros — separados por vírgula", junk) { junk = it }
            }
            "Peso" -> Field("Peso corporal (kg)", weight, true) { weight = it }
            "Estudo" -> {
                Choice("Tipo de sessão", session, listOf("Questões", "Vídeo aula", "Revisão (Anki)") + if (catalog.generic) listOf("Leitura / Prática") else emptyList()) {
                    session = it
                    subject = if (it == "Revisão (Anki)") catalog.decks.first() else nextSubject(rows, catalog)
                    topics = ""
                }
                Choice(if (session == "Revisão (Anki)") "Deck" else "Disciplina", subject,
                    (if (session == "Revisão (Anki)") catalog.decks else catalog.subjects) + listOfNotNull(existing?.exercicio)) { subject = it; topics = "" }
                if (catalog.generic && session != "Revisão (Anki)") Field("Seu assunto (personalizável)", subject) { subject = it.take(160); topics = "" }
                if (session != "Revisão (Anki)") {
                    val choices = listOf("🎯 Simulado / Visão Geral") + catalog.topics[subject].orEmpty()
                    MultiChoice(if (catalog.generic) "Tópicos de estudo" else "Tópicos do edital", choices.filter { topics.contains(it) }, choices) { topics = it.joinToString(", ") }
                    if (topics.isNotBlank()) Text(topics)
                    if (catalog.generic) Field("Seus tópicos (separados por vírgula)", topics) { topics = it.take(500) }
                }
                if (session == "Vídeo aula") Field("Vídeo aula (minutos)", video, true) { video = it }
                else {
                    Field("Tempo líquido (minutos)", duration, true) { duration = it }
                    if (session == "Revisão (Anki)") Field("Cartões revisados", reps, true) { reps = it }
                    else if (session != "Leitura / Prática") {
                        Field("Questões corretas", correct, true) { correct = it }
                        Field("Questões erradas", wrong, true) { wrong = it }
                        Choice("Fonte", source, catalog.sources + listOf(source)) { source = it }
                    }
                }
            }
        }
        error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        if (success) Text("Registro salvo. Você pode consultar o histórico.")
        Button(onClick = {
            try {
                require(!(type == "Treino" && exercise in listOf("Caminhada", "Corrida") && WalkLocationService.state.value.active)) {
                    "Pare o GPS antes de salvar para registrar a distância final."
                }
                LocalDate.parse(date); LocalTime.parse(time)
                fun int(s: String): Int = s.toIntOrNull()?.takeIf { it >= 0 } ?: error("Informe números inteiros não negativos.")
                fun decimal(s: String): Double = s.replace(',', '.').toDoubleOrNull()?.takeIf { it.isFinite() && it >= 0 } ?: error("Informe números não negativos válidos.")
                val old = existing?.asMutation()
                val base = old ?: TrainingMutation(date, time, "", "")
                val extras = existing?.extras?.toMutableMap() ?: mutableMapOf()
                fun put(key: String, n: Int) { extras[key] = JsonPrimitive(n) }
                if (type == "Treino" && format.startsWith("Circuito") && existing == null) {
                    val count = int(rounds)
                    require(count > 0) { "Insira pelo menos 1 round." }
                    require(count <= Int.MAX_VALUE / 15) { "Número de rounds muito alto." }
                    val data = listOf("Barra Fixa (Pronada)" to 5, "Flexão" to 10, "Agachamento" to 15).mapIndexed { index, (name, factor) ->
                        TrainingMutation(date, time, catalog.group(name), name, series = count, repeticoes = count * factor,
                            durationMinutes = if (index == 0) 20 else 0, extras = buildJsonObject { put("humor", mood); put("isometria_tentativas", 0); put("isometria_segundos", 0) })
                    }
                    batch(data, done)
                } else {
                    val value = if (imported) base.copy(data = date, horario = time) else when(type) {
                        "Alimentação" -> {
                            require(healthy.isNotBlank() || junk.isNotBlank()) { "Selecione ao menos um alimento." }
                            extras["tipo_refeicao"] = JsonPrimitive(mealType)
                            base.copy(data = date, horario = time, group = "Nutrição", exercicio = "Refeição Diária", healthyFood = healthy, junkFood = junk, extras=JsonObject(extras))
                        }
                        "Peso" -> {
                            val kg = decimal(weight)
                            require(kg in 1.0..500.0) { "Informe um peso entre 1 e 500 kg." }
                            base.copy(data = date, horario = time, group = "Métricas", exercicio = "Peso Diário", bodyWeight = kg)
                        }
                        "Estudo" -> {
                            val anki = session == "Revisão (Anki)"
                            val isVideo = session == "Vídeo aula"
                            val isReading = session == "Leitura / Prática"
                            val c = if (anki || isVideo || isReading) 0 else int(correct)
                            val e = if (anki || isVideo || isReading) 0 else int(wrong)
                            val total = Math.addExact(c, e)
                            put("q_certas", c); put("q_erradas", e); put("tempo_video", if (isVideo) int(video) else 0)
                            extras["topico_edital"] = JsonPrimitive(if (anki) "Revisão Espaçada" else topics.ifBlank { "Geral" })
                            extras["fonte_questoes"] = JsonPrimitive(if (anki) "Anki" else if (isVideo || isReading) "Não Aplicável" else source)
                            if (catalog.generic) extras["tipo_sessao"] = JsonPrimitive(session)
                            require(subject.isNotBlank()) { "Informe uma disciplina ou assunto." }
                            base.copy(data = date, horario = time, group = "Estudos", exercicio = subject, repeticoes = if (anki) int(reps) else total,
                                durationMinutes = if (isVideo) 0 else int(duration), extras = JsonObject(extras))
                        }
                        else -> {
                            val workoutFields = catalog.workoutFields(exercise)
                            val stairSeconds = if(exercise=="Subida Escada (Andares)") workoutSeconds(int(duration),int(durationRemainder)) else null
                            val isoSeconds = if ("isometria_segundos" in workoutFields) int(iso) else 0
                            val repetitions = if ("repeticoes" in workoutFields) int(reps) else 0
                            put("isometria_segundos", isoSeconds)
                            put("isometria_tentativas", if ("isometria_segundos" in workoutFields) repetitions else 0)
                            extras["humor"] = JsonPrimitive(mood)
                            if (existing != null && "duracao_min" in workoutFields && int(duration) != existing.durationMinutes) {
                                extras.remove("tempo_treino_segundos"); extras.remove("origem_tempo_treino")
                            }
                            measuredSeconds?.let { seconds ->
                                if ("duracao_min" in workoutFields && int(duration) == workoutMinutes(seconds)) {
                                    extras["tempo_treino_segundos"] = JsonPrimitive(seconds)
                                    extras["origem_tempo_treino"] = JsonPrimitive(timingSource)
                                }
                            }
                            if(stairSeconds!=null) {
                                extras["tempo_treino_segundos"] = JsonPrimitive(stairSeconds)
                                extras["origem_tempo_treino"] = JsonPrimitive("manual")
                            }
                            base.copy(data = date, horario = time, group = catalog.group(exercise), exercicio = exercise,
                                series = if ("series" in workoutFields) int(series) else 0,
                                repeticoes = repetitions,
                                loadKg = if ("carga_kg" in workoutFields) catalog.workoutLoad(exercise,withWeight,load) else 0.0,
                                restSeconds = if ("descanso_seg" in workoutFields) int(rest) else 0,
                                durationMinutes = if(stairSeconds!=null) workoutMinutes(stairSeconds) else if ("duracao_min" in workoutFields) int(duration) else 0,
                                distanceKm = if ("distancia_km" in workoutFields) decimal(distance) else 0.0,
                                extras = JsonObject(extras))
                        }
                    }
                    save(existing?.id, value, done)
                }
            } catch (e: Exception) { error = e.message ?: "Confira os campos antes de salvar." }
        }, enabled = !busy, modifier = Modifier.fillMaxWidth()) { Text(if (busy) "Salvando…" else "Salvar registro") }
    }
    if (embedded) Column(verticalArrangement = Arrangement.spacedBy(12.dp), content = fields) else Page(if (existing == null) "Registrar $type" else "Editar $type", fields)
}

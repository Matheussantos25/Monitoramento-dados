package com.matheussantos.solem.domain

fun measuredMillis(accumulated: Long, started: Long, now: Long, running: Boolean): Long =
    accumulated + if (running) (now - started).coerceAtLeast(0) else 0

fun workoutMinutes(seconds: Long): Int {
    require(seconds in 0..86400) { "Tempo fora do intervalo permitido." }
    return ((seconds + 59) / 60).toInt()
}

fun clockText(seconds: Long): String = "%02d:%02d:%02d".format(
    seconds / 3600, seconds / 60 % 60, seconds % 60)

fun workoutSeconds(minutes: Int, seconds: Int): Long {
    require(minutes in 0..1440 && seconds in 0..59) { "Informe minutos e segundos válidos (segundos de 0 a 59)." }
    val total = minutes * 60L + seconds
    require(total <= 86400) { "A duração máxima é 24 horas." }
    return total
}

fun com.matheussantos.solem.data.model.TrainingRecord.workoutSeconds(): Long =
    extra("tempo_treino_segundos").toLongOrNull()?.takeIf { it in 0..86400 } ?: durationMinutes * 60L

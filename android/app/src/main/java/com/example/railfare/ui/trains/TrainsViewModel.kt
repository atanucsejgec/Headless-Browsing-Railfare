package com.example.railfare.ui.trains

import com.example.railfare.data.FareApi
import com.example.railfare.data.TrainsResponse
import com.example.railfare.ui.common.LoadingViewModel

class TrainsViewModel(
    private val api: FareApi,
    private val from: String,
    private val to: String,
) : LoadingViewModel<TrainsResponse>() {
    init { load() }

    override suspend fun fetch() = api.trains(from, to)
}

private val ALL_DAYS = listOf("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")

fun formatDays(runsOn: List<String>): String =
    if (runsOn.containsAll(ALL_DAYS)) "Daily" else runsOn.joinToString(", ")

/** "02:07" -> "2h 07m" */
fun formatDuration(hhmm: String): String {
    val parts = hhmm.split(":")
    val h = parts.getOrNull(0)?.toIntOrNull() ?: return hhmm
    val m = parts.getOrNull(1) ?: return hhmm
    return "${h}h ${m}m"
}

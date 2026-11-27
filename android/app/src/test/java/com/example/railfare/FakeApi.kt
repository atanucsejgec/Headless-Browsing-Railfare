package com.example.railfare

import com.example.railfare.data.FareApi
import com.example.railfare.data.FareItem
import com.example.railfare.data.FareResponse
import com.example.railfare.data.Station
import com.example.railfare.data.Train
import com.example.railfare.data.TrainRef
import com.example.railfare.data.TrainsResponse

val BNJ = Station("BNJ", "BANGAON JN")
val SDAH = Station("SDAH", "SEALDAH")
val TRAIN = Train("33812", "BNJ SDAH LOCAL", "02:58", "05:05", "02:07",
    listOf("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"), "pass", "BNJ", "SDAH")
val FARE = FareResponse(TrainRef("33812", "BNJ SDAH LOCAL"), 79,
    listOf(FareItem("GN", "General", 20)), listOf(Station("CDP", "CHANDPARA")))

/** In-memory stand-in for the backend. Set `failWith` to make every call throw. */
class FakeApi : FareApi {
    val stationQueries = mutableListOf<String>()
    var failWith: Throwable? = null
    var stationsDelayMs = 0L

    override suspend fun stations(q: String): List<Station> {
        stationQueries += q
        if (stationsDelayMs > 0) kotlinx.coroutines.delay(stationsDelayMs)
        failWith?.let { throw it }
        return listOf(BNJ, SDAH).filter { it.name.contains(q, ignoreCase = true) || it.code.startsWith(q, true) }
    }

    override suspend fun trains(from: String, to: String): TrainsResponse {
        failWith?.let { throw it }
        return TrainsResponse(BNJ, SDAH, listOf(TRAIN))
    }

    override suspend fun fare(from: String, to: String, train: String): FareResponse {
        failWith?.let { throw it }
        return FARE
    }
}

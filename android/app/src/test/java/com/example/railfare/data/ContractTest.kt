package com.example.railfare.data

import kotlinx.serialization.decodeFromString
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** Decodes JSON captured from the real backend (src/test/resources) with the app's own models. */
class ContractTest {
    private fun res(name: String) = javaClass.classLoader!!.getResource(name)!!.readText()

    @Test fun stations() {
        val list = apiJson.decodeFromString<List<Station>>(res("stations.json"))
        assertTrue(list.isNotEmpty())
    }

    @Test fun trains() {
        val r = apiJson.decodeFromString<TrainsResponse>(res("trains.json"))
        assertEquals("BNJ", r.from.code)
        assertTrue(r.trains.any { it.number == "33812" })
    }

    @Test fun localFare() {
        val f = apiJson.decodeFromString<FareResponse>(res("fare.json"))
        assertEquals(20, f.fares.single { it.cls == "GN" }.amount)
        assertEquals(79, f.distanceKm)
        assertEquals("CHANDPARA", f.via.first().name)
    }

    @Test fun rajdhaniFareHasSeveralClasses() {
        val f = apiJson.decodeFromString<FareResponse>(res("fare_rajdhani.json"))
        assertEquals(listOf("1A", "2A", "3A"), f.fares.map { it.cls })
    }

    @Test fun errorBody() {
        val e = apiJson.decodeFromString<ApiErrorBody>(res("error.json"))
        assertEquals("train_not_on_route", e.error)
    }
}

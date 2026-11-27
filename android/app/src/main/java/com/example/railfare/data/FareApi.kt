package com.example.railfare.data

import retrofit2.http.GET
import retrofit2.http.Query

/** The three backend endpoints. Retrofit generates the HTTP code from these annotations. */
interface FareApi {
    @GET("stations")
    suspend fun stations(@Query("q") q: String): List<Station>

    @GET("trains")
    suspend fun trains(@Query("from") from: String, @Query("to") to: String): TrainsResponse

    @GET("fare")
    suspend fun fare(
        @Query("from") from: String,
        @Query("to") to: String,
        @Query("train") train: String,
    ): FareResponse
}

package com.example.railfare.data

import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.io.IOException
import java.net.SocketTimeoutException
import java.util.concurrent.TimeUnit

/** JSON settings shared by Retrofit and error parsing. Unknown fields are ignored so the backend can add fields safely. */
internal val apiJson = Json { ignoreUnknownKeys = true }

/**
 * Builds the objects the app needs, once. A tiny hand-written replacement for
 * a dependency-injection library.
 */
class AppContainer(baseUrl: String, apiKey: String) {
    private val client = OkHttpClient.Builder()
        // Every request carries the API key the backend checks.
        .addInterceptor { chain ->
            chain.proceed(chain.request().newBuilder().header("X-API-Key", apiKey).build())
        }
        // A sleeping Render server can take up to a minute to wake up.
        .readTimeout(60, TimeUnit.SECONDS)
        .connectTimeout(30, TimeUnit.SECONDS)
        .build()

    val api: FareApi = Retrofit.Builder()
        .baseUrl(if (baseUrl.endsWith("/")) baseUrl else "$baseUrl/")
        .client(client)
        .addConverterFactory(apiJson.asConverterFactory("application/json".toMediaType()))
        .build()
        .create(FareApi::class.java)
}

/** Turns any failure into a sentence a person can read. */
fun errorMessage(t: Throwable): String = when (t) {
    is HttpException -> {
        val body = t.response()?.errorBody()?.string()
        val parsed = body?.let { runCatching { apiJson.decodeFromString<ApiErrorBody>(it) }.getOrNull() }
        parsed?.message ?: "Server error (${t.code()})"
    }
    is SocketTimeoutException -> "The server took too long to answer. Please try again."
    is IOException -> "Can't reach the server. Check your internet connection."
    else -> t.message ?: "Something went wrong"
}

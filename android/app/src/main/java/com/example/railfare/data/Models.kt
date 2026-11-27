package com.example.railfare.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// These classes mirror the backend's JSON exactly (see backend/app/main.py).

@Serializable
data class Station(val code: String, val name: String)

@Serializable
data class Train(
    val number: String,
    val name: String,
    val departs: String,
    val arrives: String,
    val duration: String,
    val runsOn: List<String>,
    val type: String,
    val fromCode: String,
    val toCode: String,
)

@Serializable
data class TrainsResponse(val from: Station, val to: Station, val trains: List<Train>)

@Serializable
data class FareItem(
    @SerialName("class") val cls: String,
    val label: String,
    val amount: Int,
)

@Serializable
data class TrainRef(val number: String, val name: String)

@Serializable
data class FareResponse(
    val train: TrainRef,
    val distanceKm: Int? = null,
    val fares: List<FareItem>,
    val via: List<Station> = emptyList(),
    val currency: String = "INR",
)

@Serializable
data class ApiErrorBody(val error: String, val message: String)

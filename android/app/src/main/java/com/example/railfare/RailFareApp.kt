package com.example.railfare

import android.app.Application
import com.example.railfare.data.AppContainer

class RailFareApp : Application() {
    val container by lazy { AppContainer(BuildConfig.FARE_API_URL, BuildConfig.FARE_API_KEY) }
}

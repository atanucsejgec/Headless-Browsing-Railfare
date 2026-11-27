package com.example.railfare.ui.fare

import com.example.railfare.data.FareApi
import com.example.railfare.data.FareResponse
import com.example.railfare.ui.common.LoadingViewModel

class FareViewModel(
    private val api: FareApi,
    private val from: String,
    private val to: String,
    private val train: String,
) : LoadingViewModel<FareResponse>() {
    init { load() }

    override suspend fun fetch() = api.fare(from, to, train)
}

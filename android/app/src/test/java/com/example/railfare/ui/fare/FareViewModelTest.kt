package com.example.railfare.ui.fare

import com.example.railfare.FakeApi
import com.example.railfare.ui.common.UiState
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class FareViewModelTest {
    private val dispatcher = StandardTestDispatcher()
    private val api = FakeApi()

    @Before fun setUp() = Dispatchers.setMain(dispatcher)
    @After fun tearDown() = Dispatchers.resetMain()

    @Test fun showsFareDistanceAndVia() = runTest(dispatcher) {
        val vm = FareViewModel(api, "BNJ", "SDAH", "33812")
        advanceUntilIdle()
        val fare = (vm.state.value as UiState.Success).data
        assertEquals(20, fare.fares.single { it.cls == "GN" }.amount)
        assertEquals(79, fare.distanceKm)
        assertEquals("CHANDPARA", fare.via.first().name)
    }

    @Test fun errorThenRetry() = runTest(dispatcher) {
        api.failWith = java.io.IOException("offline")
        val vm = FareViewModel(api, "BNJ", "SDAH", "33812")
        advanceUntilIdle()
        assertEquals(UiState.Error("Can't reach the server. Check your internet connection."), vm.state.value)
        api.failWith = null
        vm.retry()
        advanceUntilIdle()
        assertTrue(vm.state.value is UiState.Success)
    }
}

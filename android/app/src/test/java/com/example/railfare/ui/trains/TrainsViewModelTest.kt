package com.example.railfare.ui.trains

import com.example.railfare.FakeApi
import com.example.railfare.TRAIN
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
class TrainsViewModelTest {
    private val dispatcher = StandardTestDispatcher()
    private val api = FakeApi()

    @Before fun setUp() = Dispatchers.setMain(dispatcher)
    @After fun tearDown() = Dispatchers.resetMain()

    @Test fun startsLoadingThenShowsTrains() = runTest(dispatcher) {
        val vm = TrainsViewModel(api, "BNJ", "SDAH")
        assertEquals(UiState.Loading, vm.state.value)
        advanceUntilIdle()
        val state = vm.state.value as UiState.Success
        assertEquals(listOf(TRAIN), state.data.trains)
    }

    @Test fun errorThenRetrySucceeds() = runTest(dispatcher) {
        api.failWith = java.io.IOException("offline")
        val vm = TrainsViewModel(api, "BNJ", "SDAH")
        advanceUntilIdle()
        assertTrue(vm.state.value is UiState.Error)
        api.failWith = null
        vm.retry()
        advanceUntilIdle()
        assertTrue(vm.state.value is UiState.Success)
    }

    @Test fun allSevenDaysIsDaily() {
        assertEquals("Daily", formatDays(listOf("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")))
    }

    @Test fun someDaysAreListed() {
        assertEquals("Mon, Tue", formatDays(listOf("Mon", "Tue")))
    }

    @Test fun durationIsReadable() {
        assertEquals("2h 07m", formatDuration("02:07"))
        assertEquals("26h 30m", formatDuration("26:30"))
        assertEquals("", formatDuration(""))
    }
}

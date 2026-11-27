package com.example.railfare.ui.search

import com.example.railfare.BNJ
import com.example.railfare.FakeApi
import com.example.railfare.SDAH
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SearchViewModelTest {
    private val dispatcher = StandardTestDispatcher()
    private val api = FakeApi()

    @Before fun setUp() = Dispatchers.setMain(dispatcher)
    @After fun tearDown() = Dispatchers.resetMain()

    @Test fun typingWaits300msThenSearchesOnce() = runTest(dispatcher) {
        val vm = SearchViewModel(api)
        vm.onFromQuery("b")
        vm.onFromQuery("ba")
        advanceTimeBy(299); runCurrent()
        assertEquals(emptyList<String>(), api.stationQueries)
        advanceTimeBy(2); runCurrent()
        assertEquals(listOf("ba"), api.stationQueries)
        assertEquals(listOf(BNJ), vm.state.value.fromSuggestions)
    }

    @Test fun oneCharacterDoesNotSearch() = runTest(dispatcher) {
        val vm = SearchViewModel(api)
        vm.onToQuery("s")
        advanceTimeBy(1000); runCurrent()
        assertTrue(api.stationQueries.isEmpty())
        assertTrue(vm.state.value.toSuggestions.isEmpty())
    }

    @Test fun pickingTwoDifferentStationsEnablesSearch() = runTest(dispatcher) {
        val vm = SearchViewModel(api)
        vm.pickFrom(BNJ)
        vm.pickTo(SDAH)
        assertTrue(vm.state.value.canSearch)
        assertEquals("BANGAON JN", vm.state.value.fromQuery)
    }

    @Test fun sameStationTwiceCannotSearch() = runTest(dispatcher) {
        val vm = SearchViewModel(api)
        vm.pickFrom(BNJ)
        vm.pickTo(BNJ)
        assertFalse(vm.state.value.canSearch)
    }

    @Test fun editingTextClearsPickedStation() = runTest(dispatcher) {
        val vm = SearchViewModel(api)
        vm.pickFrom(BNJ)
        vm.onFromQuery("BANGAON")
        assertEquals(null, vm.state.value.from)
    }

    @Test fun swapExchangesStations() = runTest(dispatcher) {
        val vm = SearchViewModel(api)
        vm.pickFrom(BNJ)
        vm.pickTo(SDAH)
        vm.swap()
        assertEquals(SDAH, vm.state.value.from)
        assertEquals(BNJ, vm.state.value.to)
    }

    @Test fun failedLookupJustShowsNoSuggestions() = runTest(dispatcher) {
        api.failWith = java.io.IOException("offline")
        val vm = SearchViewModel(api)
        vm.onFromQuery("bon")
        advanceTimeBy(301); runCurrent()
        assertTrue(vm.state.value.fromSuggestions.isEmpty())
    }

    @Test fun lateResultDoesNotLandAfterSwap() = runTest(dispatcher) {
        api.stationsDelayMs = 100
        val vm = SearchViewModel(api)
        vm.onFromQuery("ba")
        advanceTimeBy(350); runCurrent()   // request is in flight
        vm.swap()
        advanceTimeBy(500); runCurrent()
        assertTrue(vm.state.value.fromSuggestions.isEmpty())
        assertTrue(vm.state.value.toSuggestions.isEmpty())
    }

    @Test fun typingMoreDoesNotFlashEmptySuggestions() = runTest(dispatcher) {
        val vm = SearchViewModel(api)
        vm.onFromQuery("ba")
        advanceTimeBy(301); runCurrent()
        assertEquals(listOf(BNJ), vm.state.value.fromSuggestions)
        api.stationsDelayMs = 100
        vm.onFromQuery("ban")
        advanceTimeBy(350); runCurrent()   // "ban" request in flight
        vm.onFromQuery("bang")             // cancels it
        runCurrent()
        assertEquals(listOf(BNJ), vm.state.value.fromSuggestions)
    }
}

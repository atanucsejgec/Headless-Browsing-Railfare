package com.example.railfare.ui.search

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.railfare.data.FareApi
import com.example.railfare.data.Station
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class SearchState(
    val fromQuery: String = "",
    val toQuery: String = "",
    val from: Station? = null,
    val to: Station? = null,
    val fromSuggestions: List<Station> = emptyList(),
    val toSuggestions: List<Station> = emptyList(),
) {
    /** Both stations chosen from the suggestions, and they are different. */
    val canSearch: Boolean get() = from != null && to != null && from.code != to.code
}

private const val DEBOUNCE_MS = 300L
private const val MIN_CHARS = 2

class SearchViewModel(private val api: FareApi) : ViewModel() {
    private val _state = MutableStateFlow(SearchState())
    val state: StateFlow<SearchState> = _state.asStateFlow()

    private var fromJob: Job? = null
    private var toJob: Job? = null

    fun onFromQuery(text: String) {
        _state.update { it.copy(fromQuery = text, from = null) }
        fromJob?.cancel()
        fromJob = lookup(text) { list -> _state.update { it.copy(fromSuggestions = list) } }
    }

    fun onToQuery(text: String) {
        _state.update { it.copy(toQuery = text, to = null) }
        toJob?.cancel()
        toJob = lookup(text) { list -> _state.update { it.copy(toSuggestions = list) } }
    }

    fun pickFrom(station: Station) {
        fromJob?.cancel()
        _state.update { it.copy(from = station, fromQuery = station.name, fromSuggestions = emptyList()) }
    }

    fun pickTo(station: Station) {
        toJob?.cancel()
        _state.update { it.copy(to = station, toQuery = station.name, toSuggestions = emptyList()) }
    }

    fun swap() {
        // A lookup still running belongs to the old field; drop it.
        fromJob?.cancel()
        toJob?.cancel()
        _state.update {
            it.copy(from = it.to, to = it.from, fromQuery = it.toQuery, toQuery = it.fromQuery,
                fromSuggestions = emptyList(), toSuggestions = emptyList())
        }
    }

    /** Wait until the user stops typing for 300 ms, then ask the backend. */
    private fun lookup(text: String, show: (List<Station>) -> Unit): Job? {
        if (text.trim().length < MIN_CHARS) {
            show(emptyList())
            return null
        }
        return viewModelScope.launch {
            delay(DEBOUNCE_MS)
            val result = try {
                api.stations(text.trim())
            } catch (e: CancellationException) {
                throw e // user typed again: keep the current list, don't blank it
            } catch (e: Exception) {
                emptyList()
            }
            show(result)
        }
    }
}

package com.example.railfare.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.example.railfare.data.FareApi
import com.example.railfare.ui.fare.FareScreen
import com.example.railfare.ui.fare.FareViewModel
import com.example.railfare.ui.search.SearchScreen
import com.example.railfare.ui.search.SearchViewModel
import com.example.railfare.ui.trains.TrainsScreen
import com.example.railfare.ui.trains.TrainsViewModel

/** The three screens and how to move between them. */
@Composable
fun AppNav(api: FareApi) {
    val nav = rememberNavController()
    NavHost(nav, startDestination = "search") {
        composable("search") {
            val vm: SearchViewModel = viewModel(factory = viewModelFactory { initializer { SearchViewModel(api) } })
            val state by vm.state.collectAsStateWithLifecycle()
            SearchScreen(
                state = state,
                onFromQuery = vm::onFromQuery,
                onToQuery = vm::onToQuery,
                onPickFrom = vm::pickFrom,
                onPickTo = vm::pickTo,
                onSwap = vm::swap,
                onFindTrains = { from, to -> nav.navigate("trains/${from.code}/${to.code}") },
            )
        }
        composable("trains/{from}/{to}") { entry ->
            val from = entry.arguments?.getString("from").orEmpty()
            val to = entry.arguments?.getString("to").orEmpty()
            val vm: TrainsViewModel = viewModel(factory = viewModelFactory { initializer { TrainsViewModel(api, from, to) } })
            val state by vm.state.collectAsStateWithLifecycle()
            TrainsScreen(
                from = from, to = to, state = state,
                onRetry = vm::retry,
                onBack = { nav.popBackStack() },
                // Price the train between the stations it actually uses (may be a nearby station).
                onTrainClick = { t -> nav.navigate("fare/${t.fromCode}/${t.toCode}/${t.number}") },
            )
        }
        composable("fare/{from}/{to}/{train}") { entry ->
            val from = entry.arguments?.getString("from").orEmpty()
            val to = entry.arguments?.getString("to").orEmpty()
            val train = entry.arguments?.getString("train").orEmpty()
            val vm: FareViewModel = viewModel(factory = viewModelFactory { initializer { FareViewModel(api, from, to, train) } })
            val state by vm.state.collectAsStateWithLifecycle()
            FareScreen(from = from, to = to, state = state, onRetry = vm::retry, onBack = { nav.popBackStack() })
        }
    }
}

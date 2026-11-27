package com.example.railfare.ui.fare

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Card
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.example.railfare.data.FareResponse
import com.example.railfare.ui.common.ErrorView
import com.example.railfare.ui.common.LoadingView
import com.example.railfare.ui.common.UiState

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun FareScreen(
    from: String,
    to: String,
    state: UiState<FareResponse>,
    onRetry: () -> Unit,
    onBack: () -> Unit,
) {
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Fare") },
                navigationIcon = {
                    IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back") }
                },
            )
        },
    ) { padding ->
        val modifier = Modifier.padding(padding)
        when (state) {
            UiState.Loading -> LoadingView(modifier)
            is UiState.Error -> ErrorView(state.message, onRetry, modifier)
            is UiState.Success -> FareDetails(from, to, state.data, modifier)
        }
    }
}

@Composable
private fun FareDetails(from: String, to: String, fare: FareResponse, modifier: Modifier) {
    var showAllStops by rememberSaveable { mutableStateOf(false) }
    Column(
        modifier
            .padding(16.dp)
            .verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("${fare.train.name} (${fare.train.number})", style = MaterialTheme.typography.titleLarge)
        Text("$from → $to")
        fare.distanceKm?.let { Text("Distance: $it km", fontWeight = FontWeight.Medium) }

        Card(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Fare per adult (General quota)", style = MaterialTheme.typography.labelLarge)
                fare.fares.forEach { item ->
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text("${item.label} (${item.cls})")
                        Text("₹${item.amount}", fontWeight = FontWeight.Bold)
                    }
                }
            }
        }

        if (fare.via.isNotEmpty()) {
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("Via (${fare.via.size} stops)", style = MaterialTheme.typography.labelLarge)
                    val shown = if (showAllStops) fare.via else fare.via.take(5)
                    shown.forEachIndexed { i, stop ->
                        if (i > 0) HorizontalDivider()
                        Text("${stop.name} (${stop.code})")
                    }
                    if (fare.via.size > 5) {
                        TextButton(onClick = { showAllStops = !showAllStops }) {
                            Text(if (showAllStops) "Show fewer" else "Show all ${fare.via.size} stops")
                        }
                    }
                }
            }
        }

        Text(
            "Source: etrain.info. Fares can change; check IRCTC before you travel.",
            style = MaterialTheme.typography.bodySmall,
        )
    }
}

package com.example.railfare.ui.trains

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.example.railfare.data.Train
import com.example.railfare.data.TrainsResponse
import com.example.railfare.ui.common.ErrorView
import com.example.railfare.ui.common.LoadingView
import com.example.railfare.ui.common.UiState

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TrainsScreen(
    from: String,
    to: String,
    state: UiState<TrainsResponse>,
    onRetry: () -> Unit,
    onBack: () -> Unit,
    onTrainClick: (Train) -> Unit,
) {
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Trains $from → $to") },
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
            is UiState.Success -> LazyColumn(modifier) {
                item {
                    Text(
                        "${state.data.from.name} → ${state.data.to.name} · ${state.data.trains.size} trains. Tap one for its fare.",
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.padding(16.dp),
                    )
                }
                items(state.data.trains, key = { it.number + it.departs }) { train ->
                    TrainRow(train, from, to) { onTrainClick(train) }
                    HorizontalDivider()
                }
            }
        }
    }
}

@Composable
private fun TrainRow(train: Train, searchedFrom: String, searchedTo: String, onClick: () -> Unit) {
    Column(
        Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick)
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(train.number, fontWeight = FontWeight.Bold)
            Text(train.name)
        }
        Text("${train.departs} → ${train.arrives}   ${formatDuration(train.duration)}")
        Text(formatDays(train.runsOn), style = MaterialTheme.typography.bodySmall)
        // Some trains start or end at a nearby station; say so.
        if (train.fromCode != searchedFrom || train.toCode != searchedTo) {
            Text(
                "Runs ${train.fromCode} → ${train.toCode}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.tertiary,
            )
        }
    }
}

package com.example.railfare.ui.search

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.example.railfare.data.Station

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SearchScreen(
    state: SearchState,
    onFromQuery: (String) -> Unit,
    onToQuery: (String) -> Unit,
    onPickFrom: (Station) -> Unit,
    onPickTo: (Station) -> Unit,
    onSwap: () -> Unit,
    onFindTrains: (from: Station, to: Station) -> Unit,
) {
    Scaffold(topBar = { TopAppBar(title = { Text("Rail Fare") }) }) { padding ->
        Column(
            Modifier
                .padding(padding)
                .padding(16.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            StationField("From", state.fromQuery, state.from, state.fromSuggestions, onFromQuery, onPickFrom)

            OutlinedButton(onClick = onSwap, modifier = Modifier.align(Alignment.CenterHorizontally)) {
                Icon(Icons.Filled.Refresh, contentDescription = null)
                Text("  Swap")
            }

            StationField("To", state.toQuery, state.to, state.toSuggestions, onToQuery, onPickTo)

            if (state.from != null && state.from == state.to) {
                Text("From and To must be different", color = MaterialTheme.colorScheme.error)
            }

            Button(
                onClick = { onFindTrains(state.from!!, state.to!!) },
                enabled = state.canSearch,
                modifier = Modifier.fillMaxWidth(),
            ) { Text("Find trains") }
        }
    }
}

/** A text box plus a list of matching stations under it. A station must be picked from the list. */
@Composable
private fun StationField(
    label: String,
    query: String,
    picked: Station?,
    suggestions: List<Station>,
    onQuery: (String) -> Unit,
    onPick: (Station) -> Unit,
) {
    Column {
        OutlinedTextField(
            value = query,
            onValueChange = onQuery,
            label = { Text(label) },
            placeholder = { Text("Station name or code") },
            supportingText = { picked?.let { Text("Selected: ${it.name} (${it.code})") } },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        if (suggestions.isNotEmpty()) {
            Card(Modifier.fillMaxWidth()) {
                suggestions.forEachIndexed { i, s ->
                    if (i > 0) HorizontalDivider()
                    Row(
                        Modifier
                            .fillMaxWidth()
                            .clickable { onPick(s) }
                            .padding(horizontal = 16.dp, vertical = 12.dp),
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        Text(s.code, fontWeight = FontWeight.Bold)
                        Text(s.name)
                    }
                }
            }
        }
    }
}

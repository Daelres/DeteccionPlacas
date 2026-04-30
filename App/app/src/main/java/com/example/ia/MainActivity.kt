package com.example.ia

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.remember
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.ia.ui.screen.PlateScreen
import com.example.ia.ui.theme.IATheme
import com.example.ia.ui.viewmodel.PlateViewModel
import com.example.ia.ui.viewmodel.PlateViewModelFactory

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            IATheme {
                val factory = remember { PlateViewModelFactory(BuildConfig.API_BASE_URL) }
                val viewModel: PlateViewModel = viewModel(factory = factory)
                PlateScreen(viewModel = viewModel)
            }
        }
    }
}

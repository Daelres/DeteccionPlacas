package com.example.ia.ui.state

import android.net.Uri
import com.example.ia.data.model.PredictionResponse

data class UiState(
    val imageUri: Uri? = null,
    val isLoading: Boolean = false,
    val response: PredictionResponse? = null,
    val errorMessage: String? = null
)

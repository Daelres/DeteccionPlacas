package com.example.ia.ui.viewmodel

import android.content.ContentResolver
import android.net.Uri
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.ia.data.model.PredictionResponse
import com.example.ia.data.remote.ApiClient
import com.example.ia.ui.state.UiState
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody

class PlateViewModel(
    private val baseUrl: String
) : ViewModel() {
    private val _uiState = MutableStateFlow(UiState())
    val uiState: StateFlow<UiState> = _uiState.asStateFlow()

    private val api = ApiClient.create(baseUrl)

    fun setImageUri(uri: Uri?) {
        _uiState.value = _uiState.value.copy(imageUri = uri, response = null, errorMessage = null)
    }

    fun processImage(contentResolver: ContentResolver) {
        val uri = _uiState.value.imageUri ?: return
        _uiState.value = _uiState.value.copy(isLoading = true, response = null, errorMessage = null)

        viewModelScope.launch(Dispatchers.IO) {
            try {
                val inputStream = contentResolver.openInputStream(uri)
                if (inputStream == null) {
                    updateError("No se pudo leer la imagen")
                    return@launch
                }
                val bytes = inputStream.use { it.readBytes() }
                val requestBody = bytes.toRequestBody("image/*".toMediaType())
                val filePart = MultipartBody.Part.createFormData(
                    "file",
                    "imagen.jpg",
                    requestBody
                )
                val response = api.predict(filePart)
                viewModelScope.launch(Dispatchers.Main) {
                    updateSuccess(response)
                }
            } catch (ex: Exception) {
                viewModelScope.launch(Dispatchers.Main) {
                    updateError("Error de conexión: ${ex.message}")
                }
            }
        }
    }

    private fun updateSuccess(response: PredictionResponse) {
        _uiState.value = _uiState.value.copy(isLoading = false, response = response)
    }

    private fun updateError(message: String) {
        _uiState.value = _uiState.value.copy(isLoading = false, errorMessage = message)
    }
}

package com.example.ia.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider

class PlateViewModelFactory(
    private val baseUrl: String
) : ViewModelProvider.Factory {
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        if (modelClass.isAssignableFrom(PlateViewModel::class.java)) {
            @Suppress("UNCHECKED_CAST")
            return PlateViewModel(baseUrl) as T
        }
        throw IllegalArgumentException("Unknown ViewModel class")
    }
}

package com.example.ia.data.model

import com.google.gson.annotations.SerializedName

data class PredictionResponse(
    @SerializedName("resultado") val resultado: String,
    @SerializedName("mensaje") val mensaje: String,
    @SerializedName("cantidad_detecciones") val cantidadDetecciones: Int? = null,
    @SerializedName("detecciones") val detecciones: List<Deteccion> = emptyList()
)

data class Deteccion(
    @SerializedName("objeto") val objeto: String,
    @SerializedName("es_placa_probable") val esPlacaProbable: Boolean,
    @SerializedName("confianza") val confianza: Double,
    @SerializedName("bbox") val bbox: List<Float>,
    @SerializedName("texto_placa") val textoPlaca: String? = null
)

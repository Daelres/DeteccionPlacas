import io
import os
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from ultralytics import YOLO
from PIL import Image
import numpy as np

# Inicializar FastAPI
app = FastAPI(title="API de Detección y Reconocimiento de Placas - Versión II")

# Configurar CORS para permitir peticiones desde la App Flet
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Cargar el modelo de la Versión II (Entrenado con plates.yolov8.zip)
# Se asume que el modelo se ha descargado como 'best_v2.pt'
MODEL_PATH = "best_v2.pt"
if not os.path.exists(MODEL_PATH):
    # Fallback al modelo original si no existe el v2 para propósitos de despliegue inicial
    print(f"Advertencia: No se encontró {MODEL_PATH}. Usando best.pt como fallback.")
    MODEL_PATH = "best.pt"

try:
    model_v2 = YOLO(MODEL_PATH)
except Exception as e:
    print(f"Error al cargar el modelo v2: {e}")
    model_v2 = None

@app.get("/")
async def root():
    return {"message": "API Versión II activa. Modelo cargado: " + MODEL_PATH}

@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    # Verificar que el modelo esté cargado
    if model_v2 is None:
        raise HTTPException(status_code=500, detail="El modelo Versión II no está disponible.")

    # Verificar tipo de archivo
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="El archivo enviado no es una imagen válida.")

    try:
        # Leer imagen
        contents = await file.read()
        image = Image.open(io.BytesIO(contents)).convert("RGB")
        
        # Realizar inferencia con el modelo Versión II (detección de caracteres)
        results = model_v2.predict(image, conf=0.25) 
        
        detections = []
        all_chars = []

        for r in results:
            for box in r.boxes:
                cls_id = int(box.cls[0])
                name = model_v2.names[cls_id]
                conf = float(box.conf[0])
                bbox = box.xyxy[0].tolist() # [xmin, ymin, xmax, ymax]
                
                all_chars.append({
                    "char": name,
                    "conf": conf,
                    "x": bbox[0],
                    "bbox": bbox
                })

        # --- Lógica de Reconstrucción de Placa ---
        # Si el modelo detecta caracteres individuales, debemos ordenarlos de izquierda a derecha (por su coordenada X)
        if all_chars:
            # Ordenar por posición X para formar la cadena de la placa
            all_chars.sort(key=lambda x: x["x"])
            texto_placa = "".join([c["char"] for c in all_chars])
            
            # Agrupar en una única detección representativa (la placa completa)
            # Calculamos un bbox global que encierre a todos los caracteres
            xmin = min([c["bbox"][0] for c in all_chars])
            ymin = min([c["bbox"][1] for c in all_chars])
            xmax = max([c["bbox"][2] for c in all_chars])
            ymax = max([c["bbox"][3] for c in all_chars])
            
            promedio_conf = sum([c["conf"] for c in all_chars]) / len(all_chars)

            detections.append({
                "objeto": "placa",
                "es_placa_probable": True,
                "confianza": round(promedio_conf, 4),
                "bbox": [round(xmin, 2), round(ymin, 2), round(xmax, 2), round(ymax, 2)],
                "texto_placa": texto_placa
            })

        # Si no hay detecciones
        if not detections:
            return JSONResponse(
                status_code=200,
                content={
                    "resultado": "No detectado",
                    "mensaje": "No se identificaron caracteres de placa en la imagen.",
                    "detecciones": []
                }
            )

        return {
            "resultado": "Éxito",
            "mensaje": "Detección Versión II (YOLO OCR) realizada con éxito",
            "cantidad_detecciones": len(detections),
            "detecciones": detections
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error procesando la imagen: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    # Se recomienda usar un puerto diferente si se ejecutan ambas APIs simultáneamente
    uvicorn.run(app, host="0.0.0.0", port=8001)

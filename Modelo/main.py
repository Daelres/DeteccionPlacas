import io
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from ultralytics import YOLO
from PIL import Image
import numpy as np
import easyocr

# Inicializar FastAPI
app = FastAPI(title="API de Detección y Reconocimiento de Placas")

# Inicializar EasyOCR Reader (se carga una sola vez)
try:
    reader = easyocr.Reader(['en'], gpu=False) # Cambiar a gpu=True si hay soporte
except Exception as e:
    print(f"Error al inicializar EasyOCR: {e}")
    reader = None

# Configurar CORS para permitir peticiones desde la App Flet
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # En producción se debe restringir
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Cargar el modelo entrenado
try:
    model = YOLO("best.pt")
except Exception as e:
    print(f"Error al cargar el modelo: {e}")
    model = None

@app.get("/")
async def root():
    return {"message": "API de Detección de Placas activa. Use el endpoint /predict para realizar detecciones."}

@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    # Verificar que el modelo esté cargado
    if model is None:
        raise HTTPException(status_code=500, detail="El modelo no está disponible.")

    # Verificar tipo de archivo
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="El archivo enviado no es una imagen válida.")

    try:
        # Leer imagen
        contents = await file.read()
        image = Image.open(io.BytesIO(contents)).convert("RGB")
        
        # Realizar inferencia
        results = model.predict(image, conf=0.3) 
        
        detections = []
        for r in results:
            for box in r.boxes:
                cls_id = int(box.cls[0])
                name = model.names[cls_id]
                conf = float(box.conf[0])
                bbox = box.xyxy[0].tolist() # [xmin, ymin, xmax, ymax]
                
                # --- NUEVA LÓGICA DE OCR ---
                texto_reconocido = "No disponible"
                if reader:
                    try:
                        # Recortar la imagen usando el bounding box de la detección
                        # bbox está en formato [xmin, ymin, xmax, ymax]
                        left, top, right, bottom = bbox
                        # Asegurarse de que las coordenadas sean enteros para el recorte
                        crop = image.crop((int(left), int(top), int(right), int(bottom)))
                        
                        # Convertir recorte a numpy array para EasyOCR
                        crop_np = np.array(crop)
                        
                        # Realizar OCR sobre el recorte
                        ocr_results = reader.readtext(crop_np)
                        
                        # Concatenar los resultados del texto
                        if ocr_results:
                            # ocr_results es una lista de tuplas [(bbox, text, conf), ...]
                            texto_reconocido = " ".join([res[1] for res in ocr_results]).strip().upper()
                    except Exception as ocr_err:
                        print(f"Error en OCR: {ocr_err}")
                        texto_reconocido = "Error en lectura"
                # ---------------------------

                detections.append({
                    "objeto": name,
                    "es_placa_probable": name.lower() in ["car", "truck", "motorcycle", "bus", "license-plate", "placa", "license_plate", "number_plate", "plate"],
                    "confianza": round(conf, 4),
                    "bbox": [round(coord, 2) for coord in bbox],
                    "texto_placa": texto_reconocido
                })

        # Si no hay detecciones relevantes
        if not detections:
            return JSONResponse(
                status_code=200,
                content={
                    "resultado": "No detectado",
                    "mensaje": "La imagen no corresponde a una placa o no se pudo realizar la detección correspondiente.",
                    "detecciones": []
                }
            )

        return {
            "resultado": "Éxito",
            "mensaje": "Detección realizada con éxito",
            "cantidad_detecciones": len(detections),
            "detecciones": detections
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error procesando la imagen: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

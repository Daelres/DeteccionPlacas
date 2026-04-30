import flet as ft
import httpx
import os
import io
import base64
from PIL import Image, ImageDraw
from datetime import datetime
from typing import List, Dict, Any

# Configuración del API (Puerto 8001 para Versión II)
API_URL = "http://localhost:8001/predict"

# ========== BASE DE DATOS EN MEMORIA ==========
class PlacasDatabase:
    """Gestor de base de datos en memoria para placas permitidas"""
    def __init__(self):
        self.placas_permitidas: Dict[str, Dict] = {}
        # Cargar placas de demostración
        self._cargar_placas_demo()
    
    def _cargar_placas_demo(self):
        """Cargar algunas placas de demostración"""
        placas_demo = [
            {"placa": "ABC123", "propietario": "Demo 1", "estado": "Activo"},
            {"placa": "XYZ789", "propietario": "Demo 2", "estado": "Activo"},
            {"placa": "DEF456", "propietario": "Demo 3", "estado": "Activo"},
        ]
        for p in placas_demo:
            self.placas_permitidas[p["placa"].upper()] = p
    
    def agregar_placa(self, placa: str, propietario: str = "", estado: str = "Activo") -> bool:
        """Agregar una nueva placa permitida"""
        placa_upper = placa.upper().strip()
        if not placa_upper or len(placa_upper) < 3:
            return False
        
        self.placas_permitidas[placa_upper] = {
            "placa": placa_upper,
            "propietario": propietario.strip(),
            "estado": estado,
            "fecha_agregada": datetime.now().isoformat()
        }
        return True
    
    def eliminar_placa(self, placa: str) -> bool:
        """Eliminar una placa de la base de datos"""
        placa_upper = placa.upper().strip()
        if placa_upper in self.placas_permitidas:
            del self.placas_permitidas[placa_upper]
            return True
        return False
    
    def validar_placa(self, placa: str) -> Dict[str, Any]:
        """
        Validar si una placa existe en la base de datos
        Retorna: {"encontrada": bool, "estado": str, "propietario": str}
        """
        placa_upper = placa.upper().strip()
        if not placa_upper:
            return {"encontrada": False, "estado": "sin_deteccion", "propietario": ""}
        
        if placa_upper in self.placas_permitidas:
            dato = self.placas_permitidas[placa_upper]
            return {
                "encontrada": True,
                "estado": "permitido" if dato["estado"] == "Activo" else "denegado",
                "propietario": dato["propietario"]
            }
        return {"encontrada": False, "estado": "denegado", "propietario": ""}
    
    def obtener_todas_placas(self) -> List[Dict]:
        """Obtener lista de todas las placas"""
        return list(self.placas_permitidas.values())
    
    def actualizar_placa(self, placa: str, propietario: str = None, estado: str = None) -> bool:
        """Actualizar datos de una placa existente"""
        placa_upper = placa.upper().strip()
        if placa_upper not in self.placas_permitidas:
            return False
        
        if propietario is not None:
            self.placas_permitidas[placa_upper]["propietario"] = propietario.strip()
        if estado is not None:
            self.placas_permitidas[placa_upper]["estado"] = estado
        
        return True

# Instancia global de la base de datos
db = PlacasDatabase()

async def main(page: ft.Page):
    page.title = "Detector de Placas Vehiculares"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0
    page.scroll = "adaptive"
    page.window_width = 500
    page.window_height = 900
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER

    # Variables de estado
    selected_file_path = None
    original_image_bytes = None
    current_tab_index = 0

    # ========== TAB 1: DETECCIÓN DE PLACAS ==========
    
    title = ft.Text("Detección de Placas", theme_style=ft.TextThemeStyle.HEADLINE_MEDIUM, weight=ft.FontWeight.BOLD, color=ft.Colors.BLUE_900)
    subtitle = ft.Text("Carga una imagen o captura con la cámara", theme_style=ft.TextThemeStyle.BODY_LARGE, color=ft.Colors.BLUE_GREY_700)
    
    img_preview = ft.Image(
        src="",
        width=400,
        height=300,
        fit=ft.BoxFit.CONTAIN,
        border_radius=ft.BorderRadius.all(10),
        visible=False
    )

    status_text = ft.Text("", weight=ft.FontWeight.BOLD, size=16)
    validation_text = ft.Text("", weight=ft.FontWeight.BOLD, size=14)
    details_column = ft.Column(spacing=5)
    
    result_container = ft.Column(
        controls=[status_text, validation_text, details_column],
        spacing=10,
        visible=False,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER
    )
    
    loading_indicator = ft.ProgressBar(width=400, color="blue", visible=False)

    # Función para dibujar boxes en la imagen
    def get_image_with_boxes(image_bytes, detections):
        img = Image.open(io.BytesIO(image_bytes))
        draw = ImageDraw.Draw(img)
        
        for det in detections:
            bbox = det["bbox"]
            draw.rectangle(bbox, outline="red", width=5)
            label = det.get('texto_placa', 'No disponible')
            if label == "No disponible":
                label = f"{det['objeto']} ({det['confianza']})"
            
            draw.text((bbox[0], bbox[1] - 15), label, fill="red")
        
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    async def on_predict_click(e):
        nonlocal selected_file_path, original_image_bytes
        
        if not selected_file_path:
            page.snack_bar = ft.SnackBar(ft.Text("Por favor, selecciona una imagen primero."))
            page.snack_bar.open = True
            page.update()
            return

        loading_indicator.visible = True
        result_container.visible = False
        btn_predict.disabled = True
        btn_select.disabled = True
        btn_camera.disabled = True
        page.update()

        try:
            async with httpx.AsyncClient() as client:
                with open(selected_file_path, "rb") as f:
                    files = {"file": (os.path.basename(selected_file_path), f, "image/jpeg")}
                    response = await client.post(API_URL, files=files, timeout=30.0)
            
            if response.status_code == 200:
                data = response.json()
                
                # Mapeo de resultados
                if data['resultado'] == "Éxito" and data['detecciones']:
                    det = data['detecciones'][0]
                    texto_placa = det.get('texto_placa', 'No disponible').strip()
                    
                    if texto_placa and texto_placa != "No disponible":
                        # Validar placa contra BD
                        validacion = db.validar_placa(texto_placa)
                        
                        status_text.value = f"PLACA DETECTADA: {texto_placa}"
                        status_text.color = ft.Colors.BLUE_700
                        
                        if validacion["estado"] == "permitido":
                            validation_text.value = f"✓ ACCESO PERMITIDO - Propietario: {validacion['propietario']}"
                            validation_text.color = ft.Colors.GREEN_700
                        elif validacion["estado"] == "denegado":
                            validation_text.value = f"✗ ACCESO DENEGADO - Placa no registrada"
                            validation_text.color = ft.Colors.RED_700
                    else:
                        status_text.value = "No se pudo leer la placa"
                        status_text.color = ft.Colors.ORANGE_700
                        validation_text.value = "⚠ No se identificó ninguna placa"
                        validation_text.color = ft.Colors.ORANGE_700
                    
                    # Dibujar cajas
                    processed_img_bytes = get_image_with_boxes(original_image_bytes, data['detecciones'])
                    img_base64 = base64.b64encode(processed_img_bytes).decode("utf-8")
                    img_preview.src = f"data:image/png;base64,{img_base64}"
                    img_preview.visible = True
                    
                    # Mostrar detalles
                    details_column.controls.clear()
                    for det in data['detecciones']:
                        details_column.controls.append(
                            ft.Container(
                                content=ft.Column([
                                    ft.Text(f"Tipo: {det['objeto'].upper()}", weight=ft.FontWeight.BOLD),
                                    ft.Text(f"Confianza: {det['confianza']*100:.2f}%"),
                                ], spacing=2),
                                padding=10,
                                border_radius=5,
                                bgcolor=ft.Colors.BLUE_50,
                                width=400
                            )
                        )
                else:
                    status_text.value = "No se detectó placa"
                    status_text.color = ft.Colors.ORANGE_700
                    validation_text.value = "⚠ No se identificó ninguna placa en la imagen"
                    validation_text.color = ft.Colors.ORANGE_700
                    img_preview.visible = False
                    details_column.controls.clear()
                
                result_container.visible = True
            else:
                page.snack_bar = ft.SnackBar(ft.Text(f"Error del servidor: {response.text}"))
                page.snack_bar.open = True

        except Exception as ex:
            page.snack_bar = ft.SnackBar(ft.Text(f"Error de conexión: {str(ex)}"))
            page.snack_bar.open = True
        
        finally:
            loading_indicator.visible = False
            btn_predict.disabled = False
            btn_select.disabled = False
            btn_camera.disabled = False
            page.update()

    # Función común para procesar el archivo seleccionado
    async def process_selected_file(file_path: str):
        nonlocal selected_file_path, original_image_bytes
        if file_path:
            selected_file_path = file_path
            with open(selected_file_path, "rb") as f:
                original_image_bytes = f.read()
            
            img_base64 = base64.b64encode(original_image_bytes).decode("utf-8")
            img_preview.src = f"data:image/png;base64,{img_base64}"
            img_preview.visible = True
            btn_predict.visible = True
            result_container.visible = False
            page.update()

    async def on_file_result(e):
        if e.files and len(e.files) > 0:
            await process_selected_file(e.files[0].path)
        
        btn_select.disabled = False
        page.update()

    async def on_camera_result(e):
        if e.files and len(e.files) > 0:
            await process_selected_file(e.files[0].path)
        
        btn_camera.disabled = False
        page.update()

    async def select_file(e):
        btn_select.disabled = True
        page.update()
        
        file_picker.pick_files(
            allow_multiple=False,
            file_type=ft.FilePickerFileType.IMAGE
        )

    async def on_camera_click(e):
        btn_camera.disabled = True
        page.update()
        
        camera_picker.pick_files(
            allow_multiple=False,
            file_type=ft.FilePickerFileType.IMAGE,
            dialog_title="Capturar imagen con cámara"
        )

    file_picker = ft.FilePicker()
    file_picker.on_result = on_file_result
    camera_picker = ft.FilePicker()
    camera_picker.on_result = on_camera_result
    page.overlay.append(file_picker)
    page.overlay.append(camera_picker)

    btn_select = ft.Button(
        content=ft.Row([ft.Icon(ft.Icons.IMAGE), ft.Text("Seleccionar")], spacing=5),
        on_click=select_file,
        style=ft.ButtonStyle(
            color=ft.Colors.WHITE,
            bgcolor=ft.Colors.BLUE_700,
            padding=15
        ),
        expand=True
    )

    btn_camera = ft.Button(
        content=ft.Row([ft.Icon(ft.Icons.CAMERA_ALT), ft.Text("Cámara")], spacing=5),
        on_click=on_camera_click,
        style=ft.ButtonStyle(
            color=ft.Colors.WHITE,
            bgcolor=ft.Colors.PURPLE_700,
            padding=15
        ),
        expand=True
    )

    btn_predict = ft.Button(
        content=ft.Row([ft.Icon(ft.Icons.SEARCH), ft.Text("Analizar")], spacing=5),
        on_click=on_predict_click,
        visible=False,
        style=ft.ButtonStyle(
            color=ft.Colors.WHITE,
            bgcolor=ft.Colors.GREEN_700,
            padding=15
        ),
        width=400
    )

    tab1_content = ft.Column(
        [
            title,
            subtitle,
            ft.Divider(height=20, color="transparent"),
            ft.Row([btn_select, btn_camera], spacing=10, width=400),
            ft.Divider(height=10, color="transparent"),
            img_preview,
            loading_indicator,
            btn_predict,
            ft.Divider(height=20),
            result_container
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=10,
        scroll=ft.ScrollMode.AUTO
    )

    # ========== TAB 2: GESTIÓN DE PLACAS ==========

    input_placa = ft.TextField(
        label="Número de Placa",
        hint_text="Ej: ABC123",
        width=300
    )
    
    input_propietario = ft.TextField(
        label="Propietario",
        hint_text="Nombre del propietario",
        width=300
    )

    placas_list = ft.Column(spacing=5, scroll=ft.ScrollMode.AUTO)

    def refresh_placas_list():
        """Actualizar la lista de placas"""
        placas_list.controls.clear()
        placas = db.obtener_todas_placas()
        
        if not placas:
            placas_list.controls.append(
                ft.Text("No hay placas registradas", italic=True, color=ft.Colors.GREY_700)
            )
        else:
            for p in placas:
                estado_color = ft.Colors.GREEN_700 if p["estado"] == "Activo" else ft.Colors.RED_700
                
                def on_delete_click(e, placa=p["placa"]):
                    db.eliminar_placa(placa)
                    refresh_placas_list()
                    page.update()
                
                placas_list.controls.append(
                    ft.Container(
                        content=ft.Row([
                            ft.Column([
                                ft.Text(p["placa"], weight=ft.FontWeight.BOLD, size=18),
                                ft.Text(f"Propietario: {p['propietario']}", size=12),
                                ft.Text(f"Estado: {p['estado']}", color=estado_color, size=12),
                            ], spacing=2, expand=True),
                            ft.IconButton(
                                ft.Icons.DELETE,
                                icon_color=ft.Colors.RED_700,
                                on_click=on_delete_click
                            )
                        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                        padding=10,
                        border_radius=5,
                        bgcolor=ft.Colors.GREY_100,
                        width=380
                    )
                )

    async def on_add_placa_click(e):
        placa = input_placa.value
        propietario = input_propietario.value
        
        if not placa or len(placa) < 3:
            page.snack_bar = ft.SnackBar(ft.Text("Por favor ingresa una placa válida"))
            page.snack_bar.open = True
            page.update()
            return
        
        if db.agregar_placa(placa, propietario):
            input_placa.value = ""
            input_propietario.value = ""
            refresh_placas_list()
            page.snack_bar = ft.SnackBar(ft.Text(f"Placa {placa} agregada exitosamente"))
            page.snack_bar.open = True
        else:
            page.snack_bar = ft.SnackBar(ft.Text("Error al agregar la placa"))
            page.snack_bar.open = True
        
        page.update()

    btn_add_placa = ft.Button(
        content=ft.Row([ft.Icon(ft.Icons.ADD), ft.Text("Agregar Placa")], spacing=5),
        on_click=on_add_placa_click,
        style=ft.ButtonStyle(
            color=ft.Colors.WHITE,
            bgcolor=ft.Colors.GREEN_700,
            padding=15
        ),
        width=300
    )

    refresh_placas_list()

    tab2_content_col = ft.Column(
        [
            ft.Text("Gestión de Placas Permitidas", theme_style=ft.TextThemeStyle.HEADLINE_MEDIUM, weight=ft.FontWeight.BOLD, color=ft.Colors.BLUE_900),
            ft.Divider(height=20, color="transparent"),
            ft.Text("Agregar Nueva Placa", weight=ft.FontWeight.BOLD, color=ft.Colors.BLUE_700),
            input_placa,
            input_propietario,
            btn_add_placa,
            ft.Divider(height=20),
            ft.Text(f"Placas Registradas ({len(db.obtener_todas_placas())})", weight=ft.FontWeight.BOLD, color=ft.Colors.BLUE_700),
            placas_list,
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=10,
        scroll=ft.ScrollMode.AUTO
    )
    tab2_content = ft.Container(tab2_content_col, padding=20)

    # ========== NAVEGACIÓN (TABS) ==========
    # En Flet 0.84.0+, Tabs requiere length y content (estilo Flutter)
    tabs = ft.Tabs(
        length=2,
        selected_index=0,
        animation_duration=300,
        content=ft.Column([
            ft.TabBar(
                tabs=[
                    ft.Tab(label="Detección"),
                    ft.Tab(label="Gestión"),
                ]
            ),
            ft.TabBarView(
                controls=[
                    ft.Container(tab1_content, padding=20),
                    tab2_content
                ],
                expand=True
            )
        ], expand=True),
        expand=True
    )

    page.add(tabs)

if __name__ == "__main__":
    # Compatible con Flet >= 0.80.0 y versiones anteriores
    try:
        ft.run(main)
    except TypeError:
        try:
            ft.run(target=main)
        except AttributeError:
            ft.app(target=main)
    except AttributeError:
        ft.app(target=main)

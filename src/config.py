# config.py
# Todos los parámetros del proyecto en un solo sitio, para ajustarlos sin tocar el resto del código.

import os

# ---------- Cámara ----------
FUENTE = 1                 # índice de la cámara virtual de DroidCam (probar 1 o 2)
ANCHO, ALTO = 640, 480     # misma resolución que en la calibración
FPS_CAMARA = 60
ROTAR_180 = True             # True si el móvil está colocado boca abajo
PANTALLA_COMPLETA = True     # False = ventana normal (se puede agrandar arrastrando la esquina)

# Ruta a la calibración, relativa a esta carpeta (src/ -> ../calibracion/calibracion.npz)
RUTA_CALIBRACION = os.path.join(os.path.dirname(__file__), '..', 'calibracion', 'calibracion.npz')

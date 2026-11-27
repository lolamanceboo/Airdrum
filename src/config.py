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

# ---------- Tracker de Kalman ----------
# Q (ruido de proceso): cuánto nos fiamos del modelo de velocidad constante.
#   Más grande -> sigue mejor los cambios bruscos (el golpe), pero tiembla más.
# R (ruido de medida): cuánto nos fiamos de la detección.
#   Más grande -> suaviza más, pero va con más retraso.
KALMAN_Q = 1.0
KALMAN_R = 4.0
MAX_FRAMES_PERDIDA = 15     # si una bola no se ve en más frames seguidos, la damos por perdida
DIST_MAX_ASIGNACION = 80    # una detección solo se asigna a un tracker si está a menos de estos píxeles

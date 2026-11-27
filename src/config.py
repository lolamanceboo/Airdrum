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

# ---------- Batería ----------
# Cada instrumento: nombre, tipo de dibujo, centro del parche (x, y), semiejes de la elipse
# (ancho, alto), altura del cuerpo (solo tambores), color neón al golpearlo y su sonido.
# Todo en la mitad de abajo para que por arriba se puedan mover las baquetas sin que suene.
# Se dibujan en este orden (de atrás a delante).
INSTRUMENTOS = [
    {'nombre': 'Platillo', 'tipo': 'platillo', 'centro': (110, 300), 'ancho': 75, 'alto': 20, 'color': (0, 230, 255), 'sonido': 'platillo.wav'},
    {'nombre': 'Charles',  'tipo': 'charles',  'centro': (530, 310), 'ancho': 70, 'alto': 18, 'color': (255, 230, 0), 'sonido': 'charles.wav'},
    {'nombre': 'Tom 1',    'tipo': 'tambor',   'centro': (240, 330), 'ancho': 58, 'alto': 16, 'cuerpo': 50, 'color': (255, 0, 255), 'sonido': 'tom1.wav'},
    {'nombre': 'Tom 2',    'tipo': 'tambor',   'centro': (400, 330), 'ancho': 58, 'alto': 16, 'cuerpo': 50, 'color': (0, 140, 255), 'sonido': 'tom2.wav'},
    {'nombre': 'Caja',     'tipo': 'tambor',   'centro': (320, 405), 'ancho': 78, 'alto': 18, 'cuerpo': 45, 'color': (255, 120, 0), 'sonido': 'caja.wav'},
]
# Colores en BGR: amarillo, cian, magenta, naranja y azul eléctrico
CARPETA_SONIDOS = os.path.join(os.path.dirname(__file__), '..', 'sonidos')

# Golpe: la bola atraviesa el parche (la línea y = centro) hacia abajo a más de VEL_GOLPE px/frame
VEL_GOLPE = 4.0
VEL_MAXIMA = 20.0           # velocidad con la que el golpe suena al volumen máximo
TIEMPO_ENTRE_GOLPES = 0.12  # segundos mínimos entre dos golpes del mismo palo (evita dobles)
TIEMPO_ILUMINADO = 0.2      # segundos que brilla el instrumento golpeado

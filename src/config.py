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

# ---------- Detección de las bolas de las baquetas ----------
# Color de las bolas en HSV (en OpenCV H va de 0 a 180). Es una lista de rangos (bajo, alto):
# el verde fosforito cabe en un solo rango; el rojo necesitaría dos porque está en los dos extremos del tono.
RANGOS_COLOR = [((35, 100, 100), (85, 255, 255))]        # verde fosforito
# RANGOS_COLOR = [((0, 120, 70), (10, 255, 255)),        # rojo (por si volvemos a él)
#                 ((170, 120, 70), (180, 255, 255))]

# MOG2 (sustracción de fondo)
MOG2_HISTORY = 500          # cuántos frames recuerda para construir el fondo
MOG2_VAR_THRESHOLD = 16     # cuánto se puede alejar un píxel del fondo y seguir siendo fondo

TAM_KERNEL = 5              # tamaño del kernel de apertura y cierre
AREA_MINIMA = 30            # manchas más pequeñas (en píxeles) se ignoran: son ruido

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

# ---------- Desbloqueo ----------
# Choque = las dos bolas por encima de Y_CHOQUE y a menos de DIST_CHOQUE píxeles.
# Zona del choque según la x: 'I' izquierda, 'C' centro, 'D' derecha (tercios de la imagen).
CONTRASENA = ['I', 'C', 'D', 'C']
Y_CHOQUE = 160           # línea de "por encima de la cabeza"
DIST_CHOQUE = 50         # bolas más cerca que esto = choque
DIST_SEPARAR = 90        # tienen que separarse más que esto antes del siguiente choque
TIEMPO_RESET = 4.0       # segundos sin choques -> se borra lo que llevamos
TIEMPO_BLOQUEO = 3.0     # segundos bloqueado tras fallar la contraseña

# ---------- Filtro de partículas (extra) ----------
N_PARTICULAS = 300
P_RUIDO_POS = 3.0        # ruido (px) que se suma a la posición de cada partícula al predecir
P_RUIDO_VEL = 5.0        # ruido (px/frame) que se suma a la velocidad al predecir
P_SIGMA_MEDIDA = 10.0    # cuánto nos fiamos de la detección: peso = exp(-d² / (2·sigma²))

# ---------- Modo ritmo (minijuego tipo Guitar Hero, tecla m) ----------
# Cada canción: nombre, tempo (bpm = tiempos por minuto), un patrón de 4 tiempos que se repite 'vueltas' veces
# y un final. Cada golpe es (tiempo dentro del compás, instrumento). 0, 1, 2, 3 = los 4 tiempos; 0.5 = medio tiempo.
CANCIONES = [
    {'nombre': 'Pum pum clap', 'bpm': 81, 'vueltas': 8,
     'patron': [(0, 'Tom 2'), (1, 'Tom 2'), (2, 'Caja')],
     'final': [(0, 'Tom 2'), (1, 'Tom 2'), (2, 'Caja'), (3, 'Platillo')]},
    {'nombre': 'Rock basico', 'bpm': 70, 'vueltas': 6,
     'patron': [(0, 'Charles'), (1, 'Caja'), (2, 'Charles'), (3, 'Caja')],
     'final': [(0, 'Tom 1'), (1, 'Tom 2'), (2, 'Caja'), (3, 'Platillo')]},
    {'nombre': 'Redoble', 'bpm': 65, 'vueltas': 6,
     'patron': [(0, 'Tom 1'), (1, 'Tom 2'), (2, 'Caja'), (3, 'Charles')],
     'final': [(0, 'Tom 1'), (0.5, 'Tom 2'), (1, 'Caja'), (2, 'Platillo')]},
]
TIEMPOS_CUENTA = 4          # tiempos de cuenta atrás antes de empezar (tic, tic, tic, tic)
ANTICIPACION = 1.3          # segundos que se ve el anillo cerrándose antes de cada golpe
VENTANA_PERFECTO = 0.10     # golpe a menos de 0,10 s del momento justo -> PERFECTO (100 puntos)
VENTANA_BIEN = 0.25         # a menos de 0,25 s -> BIEN (50 puntos); más -> FALLO
VOLUMEN_BASE = 0.35         # volumen de la música de fondo (0-1)

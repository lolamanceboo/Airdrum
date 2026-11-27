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
    {'nombre': 'Platillo', 'tipo': 'platillo', 'centro': (115, 290), 'ancho': 48, 'alto': 15, 'color': (0, 230, 255), 'sonido': 'platillo.wav'},
    {'nombre': 'Charles',  'tipo': 'charles',  'centro': (525, 290), 'ancho': 48, 'alto': 14, 'color': (255, 230, 0), 'sonido': 'charles.wav'},
    {'nombre': 'Tom 1',    'tipo': 'tambor',   'centro': (218, 335), 'ancho': 48, 'alto': 13, 'cuerpo': 45, 'color': (255, 0, 255), 'sonido': 'tom1.wav'},
    {'nombre': 'Tom 2',    'tipo': 'tambor',   'centro': (422, 335), 'ancho': 48, 'alto': 13, 'cuerpo': 45, 'color': (0, 140, 255), 'sonido': 'tom2.wav'},
    {'nombre': 'Caja',     'tipo': 'tambor',   'centro': (320, 385), 'ancho': 48, 'alto': 14, 'cuerpo': 45, 'color': (255, 120, 0), 'sonido': 'caja.wav'},
]
# Colocados en ARCO (como una batería vista de frente) y SIN SOLAPES EN x: cada columna de la imagen es de un solo
# instrumento. Platillo 67-163 | Tom 1 170-266 | Caja 272-368 | Tom 2 374-470 | Charles 477-573.
# Por qué: el golpe es cruzar la línea del parche hacia abajo, así que si un instrumento tiene OTRO ENCIMA en la misma x,
# la baqueta cruza primero la línea del de arriba, suena ese, y el antirrebote (0,12 s) impide que cuente el de abajo.
# Antes la caja (245-395) estaba debajo de los dos toms y solo sonaba en el hueco entre ellos (305-335).
# Colores en BGR: amarillo, cian, magenta, naranja y azul eléctrico
CARPETA_SONIDOS = os.path.join(os.path.dirname(__file__), '..', 'sonidos')

# Golpe: la bola atraviesa el parche (la línea y = centro) hacia abajo a más de VEL_GOLPE px/frame
VEL_GOLPE = 4.0
VEL_MAXIMA = 20.0           # velocidad con la que el golpe suena al volumen máximo
TIEMPO_ENTRE_GOLPES = 0.12  # segundos mínimos entre dos golpes del mismo palo (evita dobles)
TIEMPO_ILUMINADO = 0.2      # segundos que brilla el instrumento golpeado

# ---------- Desbloqueo: lectura de partituras ----------
# La contraseña es una melodía de 4 notas: hay que enseñar a la cámara las 4 tarjetas en este orden
# (impresas o en la pantalla de otro móvil, pasándolas). Al acertar, AirDrum toca la melodía.
CONTRASENA = ['Do', 'Mi', 'Sol', 'La']

# Tarjeta canónica (la de tarjetas.py y la que sale al enderezar con la homografía), en píxeles
TARJETA_ANCHO, TARJETA_ALTO = 840, 594
PENTAGRAMA_Y_ABAJO = 380     # y de la línea de abajo del pentagrama
SEPARACION_LINEAS = 40       # distancia entre dos líneas seguidas
NOTA_X = 470                 # x del centro de la nota

# Clave de sol. Altura de cada nota en medios espacios desde la línea de abajo (0 = 1ª línea = Mi):
#   Do = línea adicional por debajo (-2), Re = debajo de la 1ª línea (-1), Mi = 1ª línea (0), Fa = 1er espacio (1),
#   Sol = 2ª línea (2), La = 2º espacio (3), Si = 3ª línea (4)
NOTAS = {'Do': -2, 'Re': -1, 'Mi': 0, 'Fa': 1, 'Sol': 2, 'La': 3, 'Si': 4}
FRECUENCIAS = {'Do': 261.63, 'Re': 293.66, 'Mi': 329.63, 'Fa': 349.23, 'Sol': 392.00, 'La': 440.00, 'Si': 493.88}   # Hz (Do4 a Si4)

# SIFT (reconocer la tarjeta y su homografía)
SIFT_ESCALA = 0.5            # SIFT se pasa sobre el frame a la mitad de tamaño: ~4 veces más rápido
SIFT_RATIO = 0.75            # test del ratio de Lowe
SIFT_MIN_INLIERS = 15        # inliers mínimos de RANSAC para creer que hay una tarjeta

# Hough (líneas del pentagrama) y cabeza de la nota
HOUGH_UMBRAL = 80            # votos mínimos de una línea
HOUGH_LONG_MIN = 200         # longitud mínima (px): descarta la línea adicional, la plica y los bordes de las figuras
RADIO_MIN_NOTA = 8           # grosor mínimo (máximo de la transformada de distancia) para ser una cabeza de nota

# Decodificador
FRAMES_ESTABLE = 8           # frames seguidos leyendo la MISMA nota para aceptar la tarjeta
FRAMES_SIN_TARJETA = 8       # frames seguidos sin ver ninguna tarjeta para dar la anterior por quitada
TIEMPO_RESET = 10.0          # segundos sin aceptar tarjetas -> se borra lo que llevamos
TIEMPO_BLOQUEO = 3.0         # segundos bloqueado tras fallar la contraseña
DURACION_NOTA = 0.35         # segundos de cada nota al tocar la melodía al desbloquear

# ---------- Filtro de partículas (extra) ----------
N_PARTICULAS = 300
P_RUIDO_POS = 3.0        # ruido (px) que se suma a la posición de cada partícula al predecir
P_RUIDO_VEL = 5.0        # ruido (px/frame) que se suma a la velocidad al predecir
P_SIGMA_MEDIDA = 10.0    # cuánto nos fiamos de la detección: peso = exp(-d² / (2·sigma²))

# ---------- Modo ritmo (minijuego tipo Guitar Hero, tecla m) ----------
# Cada canción: nombre, tempo (bpm = tiempos por minuto) y sus compases. Cada compás tiene 4 tiempos (0, 1, 2, 3)
# y es una lista de golpes (tiempo dentro del compás, instrumento).
# Las canciones van despacio y casi nunca repiten el mismo tambor dos veces seguidas, para que se vea claro
# a cuál hay que darle y dé tiempo a mover la baqueta de un tambor a otro.
CANCIONES = [
    # 1) Fácil: un golpe cada 2 tiempos (1,5 s entre golpes), dando la vuelta a toda la batería
    {'nombre': 'Vuelta a la bateria', 'bpm': 80, 'compases': [
        [(0, 'Caja'), (2, 'Tom 1')],
        [(0, 'Tom 2'), (2, 'Caja')],
        [(0, 'Charles'), (2, 'Tom 1')],
        [(0, 'Platillo'), (2, 'Caja')],
        [(0, 'Tom 1'), (2, 'Tom 2')],
        [(0, 'Charles'), (2, 'Caja')],
        [(0, 'Tom 2'), (2, 'Tom 1')],
        [(0, 'Caja'), (2, 'Platillo')],
    ]},
    # 2) Media: un golpe por tiempo (1 s entre golpes), ritmo de rock con charles y caja y redobles de toms
    {'nombre': 'Rock tranquilo', 'bpm': 60, 'compases': [
        [(0, 'Charles'), (1, 'Caja'), (2, 'Charles'), (3, 'Caja')],
        [(0, 'Tom 1'), (1, 'Caja'), (2, 'Tom 2'), (3, 'Caja')],
        [(0, 'Charles'), (1, 'Caja'), (2, 'Charles'), (3, 'Caja')],
        [(0, 'Tom 1'), (1, 'Tom 2'), (2, 'Caja'), (3, 'Platillo')],
        [(0, 'Charles'), (1, 'Caja'), (2, 'Tom 1'), (3, 'Caja')],
        [(0, 'Tom 2'), (1, 'Caja'), (2, 'Charles'), (3, 'Caja')],
        [(0, 'Tom 1'), (1, 'Tom 2'), (2, 'Caja'), (3, 'Platillo')],
    ]},
    # 3) Difícil: empieza despacio y al final mete golpes más seguidos
    {'nombre': 'Gran final', 'bpm': 70, 'compases': [
        [(0, 'Platillo'), (2, 'Caja')],
        [(0, 'Charles'), (2, 'Tom 2')],
        [(0, 'Tom 1'), (1, 'Caja'), (2, 'Tom 2'), (3, 'Caja')],
        [(0, 'Charles'), (1, 'Caja'), (2, 'Platillo'), (3, 'Caja')],
        [(0, 'Tom 1'), (1, 'Tom 2'), (2, 'Tom 1'), (3, 'Tom 2')],
        [(0, 'Caja'), (1, 'Charles'), (2, 'Caja'), (3, 'Platillo')],
        [(0, 'Tom 1'), (1, 'Tom 2'), (2, 'Caja')],
        [(0, 'Platillo')],
    ]},
]
TIEMPOS_CUENTA = 4          # tiempos de cuenta atrás antes de empezar (tic, tic, tic, tic)
ENCENDIDO_ANTES = 0.5       # el tambor se enciende 0,5 s antes de su momento (lo que se tarda en reaccionar y bajar la baqueta)
VENTANA_PERFECTO = 0.15     # golpe a menos de 0,15 s del momento justo -> PERFECTO (100 puntos)
VENTANA_BIEN = 0.35         # a menos de 0,35 s -> BIEN (50 puntos); más -> FALLO
LATENCIA = 0.10             # segundos que tarda en llegarnos un golpe (cámara del móvil + tracker). Se resta al instante
                            # del golpe. Para ajustarla: la pantalla final enseña el desfase medio; si pone "80 ms tarde",
                            # sumar 0.08; si pone "pronto", restar. Con el móvil por USB suele ser menor que por wifi
VOLUMEN_BASE = 0.6          # volumen de la música de fondo (0-1)
VOLUMEN_GUIA = 0.6          # dentro de la música de fondo, volumen de los golpes guía (lo que hay que tocar) frente al bajo

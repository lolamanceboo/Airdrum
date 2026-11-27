"""
OBJETIVO

Hacer las fotos del damero para calibrar la cámara. Abre la cámara (el móvil), enseña si encuentra el damero
y guarda una foto al pulsar 'c'.

Las fotos se sacan del MISMO vídeo que usará AirDrum (640x480, 60 FPS), para que la calibración valga
para esa resolución y ese encuadre. Hacemos unas 20: damero quieto y plano, inclinado, cerca, lejos y en las esquinas.
Ojo: no tocar el zoom del móvil después de calibrar.

Teclas: c = guardar foto (solo si se ve el damero)  |  d = activar/desactivar la búsqueda del damero  |  q = salir
"""

import os
import time
import cv2

# Fuente de vídeo:
#   - Si la app del móvil (Iriun, DroidCam por USB...) aparece como webcam: un número (0, 1, 2...)
#   - Si va por wifi: la URL que da la app, por ejemplo 'http://192.168.1.35:4747/video'
FUENTE = 1

# Esquinas INTERIORES del damero (donde se tocan 4 cuadrados), no el número de cuadrados: 9x7 cuadrados -> (8, 6)
DAMERO = (8, 6)

CARPETA = 'imagenes_calibracion'
os.makedirs(CARPETA, exist_ok=True)     # crea la carpeta si no existe

# 1. ABRIR LA CÁMARA a la misma resolución que usaremos en AirDrum
cap = cv2.VideoCapture(FUENTE)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
cap.set(cv2.CAP_PROP_FPS, 60)

if not cap.isOpened():
    print('No se ha podido abrir la cámara. Revisa FUENTE.')
    exit()

guardadas = 0          # fotos guardadas
buscar_damero = True   # con la búsqueda apagada ('d') se ven los FPS reales: buscar el damero ralentiza
frames_contados = 0
fps = 0
t_inicio = time.time()

# 2. BUCLE: enseñar la cámara, buscar el damero y guardar fotos
while True:
    ok, frame = cap.read()
    if not ok:
        print('No llegan frames de la cámara.')
        break

    # 2.1 FPS: cuántos frames llegan en cada segundo (para comprobar que de verdad son 60)
    frames_contados += 1
    if time.time() - t_inicio >= 1:
        fps = frames_contados / (time.time() - t_inicio)
        frames_contados = 0
        t_inicio = time.time()

    # 2.2 BUSCAR EL DAMERO en una copia (vista): así la foto que guardamos no lleva los dibujos
    vista = frame.copy()
    encontrado = False
    if buscar_damero:
        gris = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)       # findChessboardCorners trabaja en escala de grises
        # FAST_CHECK: si no hay damero, se rinde rápido (para que el vídeo no vaya a trompicones)
        encontrado, esquinas = cv2.findChessboardCorners(gris, DAMERO, flags=cv2.CALIB_CB_FAST_CHECK)
        if encontrado:
            cv2.drawChessboardCorners(vista, DAMERO, esquinas, encontrado)    # dibuja las esquinas encontradas

    # 2.3 Texto con la resolución REAL (la cámara puede no hacer caso a set()), los FPS y las fotos guardadas
    alto, ancho = frame.shape[:2]
    texto = f'{ancho}x{alto} | FPS: {fps:.0f} | guardadas: {guardadas}'
    cv2.putText(vista, texto, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    cv2.imshow('Captura calibracion', vista)

    # 2.4 TECLAS
    tecla = cv2.waitKey(1) & 0xFF
    if tecla == ord('c') and encontrado:
        # Se guarda el frame original, sin los dibujos
        cv2.imwrite(os.path.join(CARPETA, f'img_{guardadas:02d}.png'), frame)    # img_00.png, img_01.png...
        guardadas += 1
        print(f'Foto {guardadas} guardada')
    elif tecla == ord('d'):
        buscar_damero = not buscar_damero
    elif tecla == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()

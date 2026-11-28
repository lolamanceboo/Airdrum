"""
OBJETIVO

Abrir la cámara del móvil y entregar cada frame ya listo para usar:

    sin distorsión (con la calibración) + girado 180° (el móvil está boca abajo) + en espejo

Todo el programa trabaja a 640x480: la calibración solo vale para esa resolución.
"""

import time
import cv2
import numpy as np
import config


class Camara:
    def __init__(self):
        # 1. ABRIR LA CÁMARA
        self.cap = cv2.VideoCapture(config.FUENTE)                 # FUENTE = 1: la cámara virtual de DroidCam (la 0 suele ser la del portátil)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.ANCHO)        # 640 px de ancho
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.ALTO)        # 480 px de alto: la MISMA resolución que en la calibración
        self.cap.set(cv2.CAP_PROP_FPS, config.FPS_CAMARA)           # 60 FPS: a 30 la bola recorre demasiados píxeles entre frames y se pierden golpes
        # Ojo: set() es una petición, la cámara puede no hacer caso -> comprobamos los FPS reales en la prueba del final
        if not self.cap.isOpened():
            raise RuntimeError('No se ha podido abrir la cámara. Revisa FUENTE en config.py')
        # Buffer de 1 frame: si el programa va un poco más lento que la cámara, OpenCV acumula frames y leemos uno
        # VIEJO (se nota como retraso). Con 1 siempre leemos el más reciente. Algunas cámaras ignoran esta petición
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        # 2. PREPARAR LA CORRECCIÓN DE LA DISTORSIÓN (una sola vez)
        # Cargamos lo que guardó calibracion.py:
        #       K: matriz intrínseca [[fx, 0, cx], [0, fy, cy], [0, 0, 1]] (en píxeles)
        #       dist: coeficientes de distorsión (k1, k2, p1, p2, k3) con k3 = 0
        datos = np.load(config.RUTA_CALIBRACION)
        K, dist = datos['K'], datos['dist']

        # Tablas de correspondencia: para cada píxel de la imagen CORREGIDA, de qué píxel de la ORIGINAL sale
        #       mapa_x[v, u] = coordenada x en la original      mapa_y[v, u] = coordenada y en la original
        # La distorsión solo depende de la lente (no de lo que se ve), así que las tablas son siempre las mismas:
        # las calculamos aquí UNA vez y en cada frame solo hacemos remap. cv2.undistort las recalcularía en cada frame.
        self.mapa_x, self.mapa_y = cv2.initUndistortRectifyMap(
            K, dist,                         # la cámara real, con su distorsión
            None,                            # sin rotación de rectificación (solo se usa en estéreo)
            K,                               # misma K a la salida: misma escala y mismo centro
            (config.ANCHO, config.ALTO),     # tamaño de la imagen de salida
            cv2.CV_32FC1)                    # coordenadas en float: un píxel puede venir de "entre píxeles"

    # 3. LEER UN FRAME
    def leer(self):
        """
        Devuelve el siguiente frame corregido, girado y en espejo, o None si no llega imagen.
        """
        ok, frame = self.cap.read()
        if not ok:
            return None        # el móvil se ha desconectado -> main.py sale del bucle

        # 3.1 Quitar la distorsión con las tablas. La posición de la que sale cada píxel no suele ser entera:
        #     INTER_LINEAR interpola entre los 4 vecinos (más rápido que INTER_CUBIC y sin dientes como INTER_NEAREST)
        frame = cv2.remap(frame, self.mapa_x, self.mapa_y, cv2.INTER_LINEAR)

        # 3.2 Girar 180° porque el móvil está boca abajo. Va DESPUÉS de quitar la distorsión: la calibración se hizo
        #     con la imagen tal como sale del sensor, y si girásemos antes el centro óptico no estaría donde dicen las tablas
        if config.ROTAR_180:
            frame = cv2.rotate(frame, cv2.ROTATE_180)

        # 3.3 Espejo horizontal (1 = alrededor del eje vertical): el usuario se ve como en un espejo y tocar es natural
        frame = cv2.flip(frame, 1)
        return frame

    # 4. CERRAR: liberamos la cámara para que otro programa (o la siguiente ejecución) pueda abrirla
    def cerrar(self):
        self.cap.release()


# 5. VENTANA Y PANTALLA COMPLETA
def abrir_ventana(nombre):
    """
    Crea la ventana; si PANTALLA_COMPLETA, ocupa toda la pantalla.
    """
    cv2.namedWindow(nombre, cv2.WINDOW_NORMAL)      # WINDOW_NORMAL: se puede cambiar de tamaño (AUTOSIZE la deja fija a 640x480)
    if config.PANTALLA_COMPLETA:
        cv2.setWindowProperty(nombre, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)


_fondo = {}     # fondo negro de cada ventana a pantalla completa (se reutiliza entre frames)


def mostrar(nombre, frame):
    """
    Enseña el frame. A pantalla completa lo agrandamos con la MISMA escala en x e y (para no deformarlo)
    y rellenamos de negro lo que sobra a los lados.
    Ojo: esto es solo para verlo; todo el procesado se hace a 640x480.
    """
    if config.PANTALLA_COMPLETA:
        _, _, w, h = cv2.getWindowImageRect(nombre)          # tamaño real de la ventana (= la pantalla)
        if w > 0 and h > 0:
            # Escala = la menor de las dos, para que quepa entero sin deformarse
            #   p. ej. pantalla 1920x1080: min(1920/640, 1080/480) = min(3, 2.25) = 2.25 -> imagen de 1440x1080
            escala = min(w / frame.shape[1], h / frame.shape[0])     # shape = (alto, ancho, canales)
            grande = cv2.resize(frame, None, fx=escala, fy=escala)
            # Fondo negro del tamaño de la pantalla: lo creamos UNA vez y lo reutilizamos (crear una imagen de
            # 1920x1080 en cada frame costaba ~1 ms). Solo se vuelve a crear si cambia el tamaño de la ventana
            if _fondo.get(nombre) is None or _fondo[nombre].shape[:2] != (h, w):
                _fondo[nombre] = np.zeros((h, w, 3), np.uint8)
            fondo = _fondo[nombre]
            y0 = (h - grande.shape[0]) // 2                           # márgenes para dejarla centrada
            x0 = (w - grande.shape[1]) // 2
            fondo[y0:y0 + grande.shape[0], x0:x0 + grande.shape[1]] = grande    # pegamos la imagen en el centro
            frame = fondo
    cv2.imshow(nombre, frame)


# PRUEBA: python camara.py
# Para probar este archivo solo (sin detección ni batería): abre la cámara corregida y escribe los FPS.
# Esperamos ver:
#   - la imagen derecha (no boca abajo) y en espejo: si levantamos la mano derecha, se mueve la de la derecha
#   - las líneas rectas de la habitación (marcos, estanterías) rectas también en los bordes
#   - unos 60 FPS; si salen 30, la cámara no ha aceptado los 60 FPS (revisar la app del móvil)
# Teclas: q = salir
if __name__ == '__main__':
    cam = Camara()
    frames, fps, t0 = 0, 0, time.time()
    while True:
        frame = cam.leer()
        if frame is None:
            print('No llegan frames')
            break

        # FPS: contamos frames y cada segundo dividimos entre el tiempo que ha pasado
        frames += 1
        if time.time() - t0 >= 1:
            fps = frames / (time.time() - t0)
            frames, t0 = 0, time.time()
        cv2.putText(frame, f'FPS: {fps:.0f}', (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.imshow('Camara AirDrum', frame)

        # waitKey(1): espera 1 ms a una tecla y además es lo que hace que la ventana se redibuje
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    cam.cerrar()
    cv2.destroyAllWindows()

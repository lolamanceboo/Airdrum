"""
OBJETIVO

Sistema de seguridad: antes de tocar hay que desbloquear AirDrum enseñando a la cámara 4 tarjetas de partitura
en un orden concreto (la contraseña es una melodía). Cada tarjeta es un pentagrama en clave de sol con una nota,
y la ALTURA de la nota dice cuál es (Do, Re, Mi...). Las tarjetas pueden estar impresas o en la pantalla de un móvil.

    Detección de patrones (LectorPartituras), en dos pasos:
        1) SIFT + homografía (RANSAC): ¿hay una tarjeta en el frame y dónde? -> la enderezamos (warpPerspective)
        2) Otsu + Canny + Hough: las 5 líneas del pentagrama y su separación
           + transformada de distancia: dónde está la cabeza de la nota -> su altura -> la nota
    Extracción de información (Desbloqueo): decodificador con memoria que guarda hasta 4 notas y al cuarto
        las compara con la contraseña -> si coinciden se desbloquea (y suena la melodía); si no, se bloquea unos
        segundos y se borra.

SIFT es lo más caro de todo el programa, así que solo se ejecuta MIENTRAS ESTÁ BLOQUEADO.
"""

import time
import cv2
import numpy as np
import pygame
import config
from tarjetas import dibujar_tarjeta
from ritmo import tono

AA = cv2.LINE_AA


class LectorPartituras:
    def __init__(self):
        # 1. PLANTILLA: la tarjeta sin nota, dibujada con el mismo código que las tarjetas impresas.
        #    Sus puntos SIFT se calculan UNA vez aquí; en cada frame solo se calculan los del frame.
        self.plantilla = dibujar_tarjeta(None)
        self.sift = cv2.SIFT_create()
        self.kp_plantilla, self.des_plantilla = self.sift.detectAndCompute(self.plantilla, None)

        # Emparejador por FUERZA BRUTA con distancia euclídea (los descriptores SIFT son vectores de 128 números).
        # Compara cada descriptor del frame (~300) con todos los de la plantilla (~1000): ~2 ms. Lo medimos contra
        # FLANN (el del Lab 4) y FLANN tardaba ~10 ms, porque construye su índice de nuevo en cada frame
        self.emparejador = cv2.BFMatcher(cv2.NORM_L2)

        # Esquinas de la tarjeta canónica, para dibujar dónde está la tarjeta en el frame
        W, H = config.TARJETA_ANCHO, config.TARJETA_ALTO
        self.esquinas_plantilla = np.float32([[0, 0], [W, 0], [W, H], [0, H]]).reshape(-1, 1, 2)

        # Guardamos los pasos intermedios para enseñarlos en la prueba del final (y para el informe)
        self.carta = None          # tarjeta enderezada
        self.bordes = None         # Canny de la zona del pentagrama
        self.lineas_y = []         # y de las 5 líneas encontradas
        self.binaria = None        # zona del pentagrama binarizada (Otsu)
        self.cabeza = None         # (x, y, radio) de la cabeza de la nota
        self.n_inliers = 0

    # 2. SIFT: ¿HAY UNA TARJETA? ¿DÓNDE?
    def buscar_tarjeta(self, gris):
        """
        Devuelve la homografía H (plantilla -> frame) o None si no hay tarjeta.
        """
        # 2.1 Puntos SIFT del frame, a la mitad de tamaño (4 veces menos píxeles -> mucho más rápido).
        #     SIFT es invariante a escala, así que la tarjeta se sigue reconociendo
        pequeno = cv2.resize(gris, None, fx=config.SIFT_ESCALA, fy=config.SIFT_ESCALA, interpolation=cv2.INTER_AREA)
        kp, des = self.sift.detectAndCompute(pequeno, None)
        self.n_inliers = 0
        if des is None or len(kp) < 2:
            return None

        # 2.2 Emparejar con la plantilla + TEST DEL RATIO DE LOWE: nos quedamos con un emparejamiento solo si el mejor
        #     vecino está claramente más cerca que el segundo (si no, el punto es ambiguo: p. ej. una de las líneas)
        pares = self.emparejador.knnMatch(des, self.des_plantilla, k=2)     # los 2 vecinos más cercanos de cada punto del frame
        buenos = [p[0] for p in pares if len(p) == 2 and p[0].distance < config.SIFT_RATIO * p[1].distance]
        if len(buenos) < config.SIFT_MIN_INLIERS:
            return None

        # 2.3 HOMOGRAFÍA con RANSAC: la transformación plantilla -> frame que cumplen la mayoría de parejas.
        #     Las que no encajan (outliers) se descartan. Dividimos entre la escala para volver al frame de 640x480
        #     queryIdx = índice del punto en el frame, trainIdx = índice del punto en la plantilla
        origen = np.float32([self.kp_plantilla[m.trainIdx].pt for m in buenos]).reshape(-1, 1, 2)
        destino = np.float32([kp[m.queryIdx].pt for m in buenos]).reshape(-1, 1, 2) / config.SIFT_ESCALA
        H, mascara = cv2.findHomography(origen, destino, cv2.RANSAC, 5.0)
        if H is None:
            return None
        self.n_inliers = int(mascara.sum())
        if self.n_inliers < config.SIFT_MIN_INLIERS:
            return None

        # 2.4 Comprobación de sentido común: la tarjeta tiene que verse como un cuadrilátero convexo y no diminuto.
        #     Una homografía absurda (por pocos inliers) da esquinas cruzadas
        esquinas = cv2.perspectiveTransform(self.esquinas_plantilla, H)
        if not cv2.isContourConvex(esquinas.astype(np.int32)) or cv2.contourArea(esquinas) < 0.03 * gris.size:
            return None
        return H

    # 3. HOUGH: LÍNEAS DEL PENTAGRAMA Y ALTURA DE LA NOTA
    def leer_nota(self, carta):
        """
        carta = la tarjeta ya enderezada (840x594, en gris). Devuelve la nota ('Do', 'Re'...) o None.
        No nos fiamos de que la homografía sea perfecta: en vez de suponer dónde están las líneas, las MEDIMOS.
        """
        # 3.1 Zona del pentagrama (entre las bandas de figuras de arriba y de abajo)
        self.lineas_y, self.cabeza = [], None
        y0, y1, x0, x1 = 185, 455, 40, 800
        zona = carta[y0:y1, x0:x1]

        # 3.2 BINARIZAR con Otsu (umbral automático): tinta = 255, papel = 0. Con la tarjeta lejos, al enderezarla
        #     las líneas salen borrosas y Canny directamente sobre el gris las rompe en trocitos; binarizando quedan nítidas
        _, self.binaria = cv2.threshold(cv2.GaussianBlur(zona, (5, 5), 0), 0, 255,
                                        cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        # 3.3 Canny (bordes) + HoughLinesP (segmentos rectos). Con longitud mínima de 200 px solo pasan las líneas
        #     del pentagrama: la línea adicional (80 px), la plica y los bordes de la nota son más cortos.
        #     maxLineGap = 40: une los dos trozos de una línea cortada por la nota.
        #     Antes de Hough DILATAMOS los bordes (3x3): si la homografía no es perfecta, una línea enderezada queda un
        #     poco ondulada y su borde de 1 px no cae entero en una sola recta de Hough (le faltan votos). Engordado a
        #     3 px, sí. En las pruebas, sin dilatar se perdía una línea en el 5 % de los frames; dilatando, en ninguno
        self.bordes = cv2.dilate(cv2.Canny(self.binaria, 50, 150), np.ones((3, 3), np.uint8))
        segmentos = cv2.HoughLinesP(self.bordes, 1, np.pi / 180, config.HOUGH_UMBRAL,
                                    minLineLength=config.HOUGH_LONG_MIN, maxLineGap=40)
        if segmentos is None:
            return None

        # 3.4 Nos quedamos con los horizontales (|dy| pequeño) y su altura media.
        #     reshape(-1, 4): una fila (xa, ya, xb, yb) por segmento (según la versión de OpenCV viene como Nx1x4 o Nx4)
        ys = sorted((ya + yb) / 2 for xa, ya, xb, yb in segmentos.reshape(-1, 4) if abs(yb - ya) < 0.05 * abs(xb - xa))

        # 3.5 AGRUPAR: cada línea impresa da varios segmentos (Canny marca su borde de arriba y el de abajo,
        #     y la nota la corta en dos). Los que están a menos de 0,4 separaciones (16 px) son la misma línea
        lineas = []
        for y in ys:
            if lineas and y - lineas[-1][-1] < 0.4 * config.SEPARACION_LINEAS:
                lineas[-1].append(y)
            else:
                lineas.append([y])
        self.lineas_y = [y0 + np.mean(g) for g in lineas]

        # 3.6 Tiene que haber EXACTAMENTE 5 líneas y equiespaciadas. Si no, la tarjeta está mal enderezada,
        #     tapada o borrosa -> no leemos nada (mejor no leer que leer mal)
        if len(self.lineas_y) != 5:
            return None
        difs = np.diff(self.lineas_y)
        if difs.std() > 0.15 * difs.mean():
            return None
        separacion = difs.mean()          # medida, no la teórica: así da igual que la homografía tenga algo de escala
        y_abajo = self.lineas_y[-1]

        # 3.7 CABEZA DE LA NOTA con la TRANSFORMADA DE DISTANCIA: a cada píxel de tinta le pone su distancia al papel
        #     más cercano. Las líneas y la plica son finas (distancia pequeña) y la cabeza es gorda, así que el MÁXIMO
        #     de la columna de la nota es el centro de la cabeza, aunque la plica y las líneas la toquen
        xa = config.NOTA_X - 80 - x0                        # columna de la nota, en coordenadas de la zona
        columna = self.binaria[:, xa:xa + 160]
        distancia = cv2.distanceTransform(columna, cv2.DIST_L2, 5)
        _, radio, _, (cx, cy) = cv2.minMaxLoc(distancia)    # radio = valor del máximo, (cx, cy) = dónde está
        if radio < config.RADIO_MIN_NOTA:
            return None                                     # nada tan gordo como una cabeza: no hay nota
        self.cabeza = (x0 + xa + cx, y0 + cy, radio)
        y_nota = y0 + cy

        # 3.8 ALTURA -> POSICIÓN: cuántos medios espacios está por encima de la línea de abajo (redondeando;
        #     negativa si está por debajo, como el Do). Entre dos posiciones hay 20 px: se puede equivocar la
        #     homografía en casi 10 px sin que cambie la lectura
        posicion = int(round((y_abajo - y_nota) / (separacion / 2)))
        return next((nota for nota, p in config.NOTAS.items() if p == posicion), None)

    # 4. TODO JUNTO
    def procesar(self, frame):
        """
        Devuelve (esquinas, nombre):
            esquinas = las 4 esquinas de la tarjeta en el frame (para dibujarla), o None si no hay tarjeta
            nombre   = la nota leída, o None si hay tarjeta pero no se ha podido leer bien
        """
        # La cámara nos da la imagen EN ESPEJO, y SIFT no es invariante a la reflexión (una tarjeta en espejo
        # tiene otros descriptores). Deshacemos el espejo solo aquí, para leer la tarjeta al derecho
        gris = cv2.flip(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), 1)
        H = self.buscar_tarjeta(gris)
        if H is None:
            self.carta = None
            return None, None

        # Enderezar: cada píxel de la tarjeta canónica se busca en el frame con H (WARP_INVERSE_MAP: H va de la plantilla
        # al frame y queremos lo contrario)
        self.carta = cv2.warpPerspective(gris, H, (config.TARJETA_ANCHO, config.TARJETA_ALTO),
                                         flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
        nombre = self.leer_nota(self.carta)

        # Esquinas en el frame en espejo (el que se ve en pantalla): x -> ancho - 1 - x
        esquinas = cv2.perspectiveTransform(self.esquinas_plantilla, H).reshape(-1, 2)
        esquinas[:, 0] = frame.shape[1] - 1 - esquinas[:, 0]
        return esquinas, nombre


class Desbloqueo:
    def __init__(self):
        self.lector = LectorPartituras()
        self.memoria = []             # MEMORIA del decodificador: notas aceptadas, p. ej. ['Do', 'Mi']
        self.abierto = False          # True cuando se ha acertado la contraseña
        self.melodia = []             # la melodía acertada (para tocarla al desbloquear)
        self.ultima_aceptada = None   # última nota aceptada (para saber si la tarjeta ha cambiado)
        self.candidato = None         # nota que se está leyendo ahora
        self.frames_estable = 0       # cuántos frames seguidos se lleva leyendo el candidato
        self.frames_sin_tarjeta = 0   # cuántos frames seguidos sin ver ninguna tarjeta
        self.esperando_quitar = False # tras aceptar una tarjeta hay que quitarla o cambiar de nota antes de la siguiente
        self.ultima_nota = 0.0        # instante de la última tarjeta aceptada (para borrar la memoria si pasa mucho)
        self.bloqueado_hasta = 0.0    # instante hasta el que está bloqueado tras fallar
        self.mensaje = ''
        self.esquinas, self.leida = None, None   # lo que se ve en este frame (para dibujarlo)

    def olvidar(self):
        """
        Reset manual (tecla r): borra lo que llevamos sin bloquear.
        """
        self.memoria, self.candidato, self.frames_estable = [], None, 0
        self.mensaje = 'Memoria borrada'

    # 5. EXTRACCIÓN DE INFORMACIÓN: decodificador con memoria
    def actualizar(self, frame):
        """
        Se llama en cada frame mientras está bloqueado. Devuelve True si está desbloqueado.
        """
        ahora = time.time()
        self.esquinas, self.leida = None, None

        # 5.1 Abierto o castigado por fallar -> no miramos nada (ni gastamos tiempo en SIFT)
        if self.abierto or ahora < self.bloqueado_hasta:
            return self.abierto

        # 5.2 Si llevamos alguna nota pero la última fue hace más de 10 s -> borramos la memoria
        if self.memoria and ahora - self.ultima_nota > config.TIEMPO_RESET:
            self.memoria = []
            self.mensaje = 'Tiempo agotado'

        # 5.3 Leer la tarjeta (detección de patrones)
        self.esquinas, self.leida = self.lector.procesar(frame)

        # 5.4 ¿YA SE PUEDE ACEPTAR OTRA TARJETA? Tras aceptar una, la misma tarjeta no puede contar dos veces.
        #     Se puede seguir de dos formas:
        #       - QUITARLA: 8 frames seguidos sin ver ninguna tarjeta (uno solo puede ser un desenfoque).
        #         Es la única forma de repetir nota (p. ej. Do, Do)
        #       - CAMBIAR DE NOTA: se lee una nota distinta de la última aceptada (al pasar la foto en el móvil
        #         la tarjeta no desaparece, solo cambia la nota)
        if self.esquinas is None:
            self.frames_sin_tarjeta += 1
            if self.frames_sin_tarjeta >= config.FRAMES_SIN_TARJETA:
                self.esperando_quitar = False
            self.candidato, self.frames_estable = None, 0
            return False
        self.frames_sin_tarjeta = 0
        if self.esperando_quitar:
            if self.leida is None or self.leida == self.ultima_aceptada:
                return False
            self.esperando_quitar = False      # otra nota: seguimos (y la estabilidad de abajo decide si se acepta)

        # 5.5 ESTABILIDAD: hay que leer la MISMA nota 8 frames seguidos. Una lectura suelta mal hecha (la tarjeta
        #     moviéndose, borrosa) no basta para cambiar la contraseña
        if self.leida is not None and self.leida == self.candidato:
            self.frames_estable += 1
        else:
            self.candidato, self.frames_estable = self.leida, (1 if self.leida else 0)
        if self.frames_estable < config.FRAMES_ESTABLE:
            return False

        # 5.6 TARJETA ACEPTADA: a la memoria
        self.memoria.append(self.candidato)
        self.ultima_aceptada = self.candidato
        self.esperando_quitar = True
        self.ultima_nota = ahora
        self.candidato, self.frames_estable = None, 0
        self.mensaje = ''

        # 5.7 A LA CUARTA, COMPARAR CON LA CONTRASEÑA
        if len(self.memoria) == len(config.CONTRASENA):
            if self.memoria == config.CONTRASENA:
                self.abierto = True                                       # acierto -> se desbloquea la batería
                self.melodia = list(self.memoria)
                self.mensaje = 'DESBLOQUEADO'
            else:
                self.bloqueado_hasta = ahora + config.TIEMPO_BLOQUEO      # fallo -> bloqueado 3 s
                self.mensaje = 'Contrasena incorrecta'
            self.memoria = []                                             # en los dos casos se borra la memoria
        return self.abierto

    # 6. SALIDA DE VÍDEO
    def dibujar(self, frame):
        if not self.abierto:
            # 6.1 La tarjeta que se ve: amarillo = SIFT la encuentra pero no se lee la nota; verde = leída
            #     La barra de debajo se llena mientras se lee la misma nota (estabilidad)
            if self.esquinas is not None:
                color = (0, 255, 0) if self.leida else (0, 255, 255)
                cv2.polylines(frame, [self.esquinas.astype(np.int32)], True, color, 2, AA)
                x = max(int(self.esquinas[:, 0].min()), 5)               # debajo de la tarjeta, a la izquierda
                y = min(int(self.esquinas[:, 1].max()) + 25, frame.shape[0] - 15)
                texto = 'Cambiala' if self.esperando_quitar else (self.leida or '?')
                cv2.putText(frame, texto, (x, y), cv2.FONT_HERSHEY_DUPLEX, 0.7, color, 1, AA)
                llenado = min(self.frames_estable / config.FRAMES_ESTABLE, 1)
                cv2.rectangle(frame, (x, y + 6), (x + int(120 * llenado), y + 10), color, -1)

            # 6.2 Las 4 casillas de la memoria, arriba a la izquierda, con la nota de cada tarjeta aceptada
            for k in range(len(config.CONTRASENA)):
                x0 = 15 + k * 85
                cv2.rectangle(frame, (x0, 45), (x0 + 78, 80), (255, 255, 255), 2)
                if k < len(self.memoria):
                    cv2.putText(frame, self.memoria[k], (x0 + 6, 68), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, AA)

        # 6.3 Recuadro arriba a la derecha con el estado:
        #     verde = ACCESO CONCEDIDO | rojo = BLOQUEADO con la cuenta atrás | naranja = esperando tarjetas
        if self.abierto:
            texto, color = 'ACCESO CONCEDIDO', (0, 255, 0)
        elif time.time() < self.bloqueado_hasta:
            texto, color = f'BLOQUEADO {self.bloqueado_hasta - time.time():.0f} s', (0, 0, 255)
        else:
            texto, color = self.mensaje or 'Ensena las tarjetas', (0, 165, 255)
        (w, h), _ = cv2.getTextSize(texto, cv2.FONT_HERSHEY_DUPLEX, 0.6, 1)
        x0 = frame.shape[1] - w - 25
        cv2.rectangle(frame, (x0, 12), (x0 + w + 14, 22 + h + 10), color, 2)
        cv2.putText(frame, texto, (x0 + 7, 22 + h), cv2.FONT_HERSHEY_DUPLEX, 0.6, color, 1, AA)


# 7. EXTRA: AL DESBLOQUEAR, AirDrum TOCA LA MELODÍA LEÍDA
def tocar_melodia(notas):
    """
    Sintetiza la melodía con NumPy (la misma función tono() que la música del modo ritmo: seno + armónicos que se
    apagan) y la hace sonar con pygame. play() no bloquea, así que el vídeo sigue mientras suena.
    """
    if not pygame.mixer.get_init():                       # por si se usa sin la batería (prueba de este archivo)
        pygame.mixer.init(frequency=44100, size=-16, channels=1, buffer=512)
    audio = np.concatenate([tono(config.FRECUENCIAS[n], config.DURACION_NOTA, 0.25, (1.0, 0.4, 0.15))
                            for n in notas])                  # una nota detrás de otra
    audio = 0.8 * audio / np.max(np.abs(audio))               # normalizar a [-0.8, 0.8]
    sonido = pygame.mixer.Sound(buffer=(audio * 32767).astype(np.int16).tobytes())   # 16 bits con signo
    sonido.play()
    return sonido                                             # hay que guardarlo: si se borra, deja de sonar


# PRUEBA: python desbloqueo.py
# Para probar este archivo solo (sin baquetas ni batería). Contraseña por defecto: Do, Mi, Sol, La.
#   1) Enseñamos una tarjeta: se recuadra (amarillo -> verde) y, tras 8 frames, se apunta en una casilla
#   2) Si no la quitamos, no se vuelve a apuntar; al quitarla y volver a enseñarla, o al pasar a otra nota, sí
#   3) Cuatro tarjetas mal -> BLOQUEADO 3 s; dos y esperar 10 s -> 'Tiempo agotado'; r -> borra la memoria
#   4) Las cuatro bien -> ACCESO CONCEDIDO y suena la melodía
# La segunda ventana enseña los pasos: tarjeta enderezada con las líneas de Hough (rojo) y la cabeza de la nota (verde).
# Teclas: g = guardar los pasos (para el informe)   r = borrar la memoria   q = salir
if __name__ == '__main__':
    from camara import Camara, abrir_ventana, mostrar

    cam = Camara()
    desbloqueo = Desbloqueo()
    desbloqueo.melodia_tocada = False
    lector = desbloqueo.lector
    abrir_ventana('Desbloqueo')
    frames, fps, t0, n = 0, 0, time.time(), 0

    while True:
        frame = cam.leer()
        if frame is None:
            break
        original = frame.copy()
        if desbloqueo.actualizar(frame) and not desbloqueo.melodia_tocada:
            melodia = tocar_melodia(desbloqueo.melodia)      # guardamos el sonido para que no deje de sonar
            desbloqueo.melodia_tocada = True
        desbloqueo.dibujar(frame)

        # Ventana de pasos: tarjeta enderezada + líneas encontradas + cabeza de la nota (en la columna de la nota)
        if lector.carta is not None:
            pasos = cv2.cvtColor(lector.carta, cv2.COLOR_GRAY2BGR)
            for y in lector.lineas_y:
                cv2.line(pasos, (40, int(y)), (800, int(y)), (0, 0, 255), 1)
            if lector.cabeza is not None:
                x, y, r = lector.cabeza
                cv2.circle(pasos, (int(x), int(y)), int(r), (0, 200, 0), 2)
            cv2.putText(pasos, f'inliers SIFT: {lector.n_inliers}', (20, 580), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
            cv2.imshow('Pasos', pasos)

        frames += 1
        if time.time() - t0 >= 1:
            fps, frames, t0 = frames / (time.time() - t0), 0, time.time()
        cv2.putText(frame, f'FPS: {fps:.0f}', (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, AA)
        mostrar('Desbloqueo', frame)

        tecla = cv2.waitKey(1) & 0xFF
        if tecla == ord('g') and lector.carta is not None:
            cv2.imwrite(f'tarjeta{n}_1_frame.png', original)
            cv2.imwrite(f'tarjeta{n}_2_enderezada.png', lector.carta)
            cv2.imwrite(f'tarjeta{n}_3_otsu.png', lector.binaria)
            cv2.imwrite(f'tarjeta{n}_4_canny.png', lector.bordes)
            cv2.imwrite(f'tarjeta{n}_5_resultado.png', pasos)
            print(f'Guardados los pasos de la tarjeta {n}')
            n += 1
        elif tecla == ord('r'):
            desbloqueo.olvidar()
        elif tecla == ord('q'):
            break
    cam.cerrar()
    cv2.destroyAllWindows()

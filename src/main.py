"""
OBJETIVO

AirDrum completo: junta todas las piezas en el bucle principal.

    cámara -> detección -> tracker (Kalman o partículas) -> desbloqueo (bloqueado) o batería (desbloqueado) -> salida de vídeo

    1) Empieza BLOQUEADO: hay que enseñar las 4 tarjetas de partitura (notas) en el orden de la contraseña
    2) Al acertar -> ACCESO CONCEDIDO, AirDrum toca la melodía leída y la batería empieza a sonar
    3) Con la tecla m: modo ritmo (minijuego tipo Guitar Hero, ritmo.py)

Teclas: q = salir   k = cambiar entre Kalman y filtro de partículas   b = volver a bloquear
        r = borrar las tarjetas que llevamos (bloqueado) / repetir la canción (modo ritmo)
        m = tocar libre / modo ritmo   1, 2, 3, 4 = canción (modo ritmo)
        d = ver las máscaras de la detección (para buscar fallos)
"""

import time
from collections import deque
import cv2
import numpy as np
import config
from canciones import CANCIONES
from camara import Camara, abrir_ventana, mostrar
from deteccion import Detector
from kalman import TrackerKalman, actualizar_trackers
from particulas import TrackerParticulas
from desbloqueo import Desbloqueo, tocar_melodia
from bateria import Bateria, dibujar_baqueta, AA
import interfaz as ui
from ritmo import Ritmo


def crear_trackers(usar_particulas):
    """
    Dos trackers (uno por baqueta) del tipo elegido.
    Las dos clases tienen los MISMOS métodos (predecir, corregir, estado, perdido, reiniciar), así que el resto
    del programa funciona igual con cualquiera de las dos, sin ningún if -> se pueden comparar con la tecla 'k'.
    """
    if usar_particulas:
        return [TrackerParticulas(), TrackerParticulas()]
    return [TrackerKalman(), TrackerKalman()]


# 1. INICIALIZACIÓN: todo se crea UNA vez antes del bucle
cam = Camara()
detector = Detector()
bateria = Bateria(n_baquetas=2)
desbloqueo = Desbloqueo()
ritmo = Ritmo()
modo_ritmo = False                               # False = tocar libre, True = minijuego de ritmo
aviso_hasta = 0.0                                # hasta cuándo se enseña el aviso de 'desbloquea primero'
usar_particulas = False                          # empezamos con Kalman (es el tracker obligatorio)
trackers = crear_trackers(usar_particulas)
estelas = [deque(maxlen=12), deque(maxlen=12)]   # últimas 12 posiciones de cada baqueta: al añadir la 13ª, la más vieja sale sola
frames, fps, t0 = 0, 0, time.time()              # para calcular los FPS
ver_mascaras = False                             # tecla m: ventana de debug con las máscaras
abrir_ventana('AirDrum')
print('AirDrum con modo ritmo: desbloquea y pulsa m (con la ventana del juego seleccionada)')

# 2. BUCLE PRINCIPAL: una vuelta por frame (60 por segundo)
while True:
    frame = cam.leer()           # frame sin distorsión, girado y en espejo
    if frame is None:
        break

    # 2.1 DETECCIÓN (MOG2 + color) Y SEGUIMIENTO (Kalman o partículas)
    bolas = detector.procesar(frame)          # hasta 2 bolas, sin saber cuál es cuál
    actualizar_trackers(trackers, bolas)      # asigna cada detección a su tracker y corrige

    # 2.2 ¿QUÉ POSICIONES SON FIABLES? Dos umbrales:
    #   - más de FRAMES_PREDICCION (6) frames sin ver la bola (0,1 s) -> no se usa: ni se dibuja ni puede tocar.
    #     Hasta entonces usamos la PREDICCIÓN de Kalman: en mitad de un golpe rápido la bola sale borrosa y se pierde
    #     unos frames, y Kalman sigue su trayectoria, así que el golpe suena igual
    #   - más de 15 -> el tracker se da por perdido (eso lo decide t.perdido())
    posiciones = []
    for i, t in enumerate(trackers):
        if t.perdido() or t.frames_sin_ver > config.FRAMES_PREDICCION:
            if config.DIAGNOSTICO_GOLPES and bateria.y_anterior[i] is not None and desbloqueo.abierto:
                print(f'  BOLA PERDIDA (baqueta {i}) cerca de y = {bateria.y_anterior[i]:.0f}')
            posiciones.append(None)
            estelas[i].clear()        # para no dibujar una línea que salte cuando reaparezca
            bateria.olvidar(i)        # para que no haya un golpe falso al reaparecer
        else:
            posiciones.append(t.estado())     # (x, y, vx, vy)

    # 2.3 MÁQUINA DE ESTADOS: bloqueado o desbloqueado (solo la lógica; el dibujo va todo junto en 2.4)
    # Si está desbloqueado -> cada baqueta visible puede golpear.
    # En el modo ritmo, además, cada golpe se lo pasamos al minijuego para que lo puntúe
    if desbloqueo.abierto:
        for i, pos in enumerate(posiciones):
            if pos is not None:
                golpe = bateria.actualizar(i, *pos)       # *pos desempaqueta (x, y, vx, vy) en 4 argumentos
                if modo_ritmo and golpe is not None:
                    ritmo.golpe(golpe)
        if modo_ritmo:
            ritmo.actualizar(bateria)
    # Si está bloqueado -> la batería ni se dibuja ni suena: buscamos tarjetas en el frame (SIFT + Hough).
    # Va ANTES de dibujar nada encima, para que SIFT vea la imagen limpia
    elif desbloqueo.actualizar(frame):
        melodia = tocar_melodia(desbloqueo.melodia)   # acaba de desbloquearse: AirDrum toca la melodía de las tarjetas

    # 2.4 SALIDA DE VÍDEO
    # Todo lo de arriba trabaja con la imagen de 640x480 (la de la calibración). Se puede DIBUJAR sobre una copia
    # agrandada (ESCALA_VISTA = 2 -> 1280x960) para que a pantalla completa la interfaz se vea más nítida, pero
    # cuesta FPS, así que por defecto dibujamos a 640x480. Las funciones de dibujo reciben coordenadas de 640x480
    # y las escalan solas (ver interfaz.py), así que funcionan con cualquiera de las dos
    # Con ESCALA_VISTA = 1 (la opción por defecto, por FPS) no hace falta copia: dibujamos directamente sobre frame
    e = config.ESCALA_VISTA
    vista = frame if e == 1 else cv2.resize(frame, None, fx=e, fy=e, interpolation=cv2.INTER_LINEAR)
    if desbloqueo.abierto:
        bateria.dibujar(vista)
        if modo_ritmo:
            ritmo.dibujar(vista)
    desbloqueo.dibujar(vista)

    # Bounding box de cada bola detectada (fina, para no tapar)
    for b in bolas:
        x, y, w, h = b['caja']
        cv2.rectangle(vista, (int(x * e), int(y * e)), (int((x + w) * e), int((y + h) * e)), (80, 230, 0), 1, AA)

    # Baquetas: partículas (si se usan), estela, punta y flecha de velocidad.
    # Se dibujan DESPUÉS de la batería para que queden por encima
    for i, pos in enumerate(posiciones):
        if pos is None or (modo_ritmo and ritmo.terminado):     # en la pantalla final del ritmo no tapamos el texto
            continue
        # Con partículas dibujamos cada una como un punto: se ve la nube de hipótesis,
        # que se concentra cuando la bola se ve y se dispersa cuando se pierde
        if usar_particulas:
            for px, py in trackers[i].p[:, :2]:       # columnas x e y de las 300 partículas
                cv2.circle(vista, (int(px * e), int(py * e)), 2, (230, 90, 230), -1)
        estelas[i].append(pos[:2])
        dibujar_baqueta(vista, estelas[i], *pos)

    # Barra superior: tracker, FPS (contamos frames y cada segundo dividimos entre el tiempo) y estado
    frames += 1
    if time.time() - t0 >= 1:
        fps, frames, t0 = frames / (time.time() - t0), 0, time.time()
    ui.barra_superior(vista, fps, 'particulas' if usar_particulas else 'kalman', desbloqueo.abierto, modo_ritmo)
    if time.time() < aviso_hasta:     # aviso si se pulsa m estando bloqueado
        ui.aviso(vista, 'Desbloquea primero para el modo ritmo')
    mostrar('AirDrum', vista)

    # DEBUG (tecla d): máscara de color | máscara de MOG2 | máscara final, con la zona de cada instrumento.
    # Sirve para ver por qué se pierde la bola en un sitio: si falla la de color, es la luz o el desenfoque
    # (tocar RANGOS_COLOR); si falla la de MOG2, es el fondo
    if ver_mascaras:
        mascaras = [cv2.cvtColor(mk, cv2.COLOR_GRAY2BGR) for mk in (detector.color, detector.movimiento, detector.mascara)]
        for mk in mascaras:
            for ins in config.INSTRUMENTOS:
                cx, cy = ins['centro']
                if ins['tipo'] == 'tambor':
                    cv2.rectangle(mk, (cx - ins['ancho'], cy - 40), (cx + ins['ancho'], cy + 10), ins['color'], 1)
                else:    # platillos: su franja entera
                    cv2.rectangle(mk, (ins['zona'][0], config.Y_MIN_PLATILLOS), (ins['zona'][1], config.ALTO - 1), ins['color'], 1)
        cv2.imshow('Mascaras: color | MOG2 | final', cv2.resize(np.hstack(mascaras), None, fx=0.6, fy=0.6))

    # 2.5 TECLAS
    tecla = cv2.waitKey(1) & 0xFF
    if tecla == ord('q'):
        break
    # k -> cambiar de tracker: creamos trackers NUEVOS (no se puede pasar el estado de uno a otro:
    #      Kalman guarda media y covarianza, y partículas una nube). En un par de frames encuentran las bolas
    elif tecla == ord('k'):
        usar_particulas = not usar_particulas
        trackers = crear_trackers(usar_particulas)
    # b -> volver a bloquear (para enseñar el desbloqueo otra vez en la demo sin reiniciar el programa)
    # m -> cambiar entre tocar libre y el modo ritmo (solo desbloqueado; si no, aviso 2 s)
    elif tecla in (ord('m'), ord('M')) and not desbloqueo.abierto:
        aviso_hasta = time.time() + 2
    elif tecla in (ord('m'), ord('M')):
        modo_ritmo = not modo_ritmo
        if modo_ritmo:
            ritmo.empezar()
        else:
            ritmo.parar()
    # 1, 2, 3, 4 -> elegir canción   r -> repetirla (en el modo ritmo)
    elif modo_ritmo and tecla in (ord('1'), ord('2'), ord('3'), ord('4')):
        ritmo.empezar(min(tecla - ord('1'), len(CANCIONES) - 1))
    elif modo_ritmo and tecla == ord('r'):
        ritmo.empezar()
    elif tecla == ord('b'):
        modo_ritmo = False
        ritmo.parar()
        desbloqueo = Desbloqueo()
        bateria.olvidar(0)       # que al volver a desbloquear no se compare con posiciones viejas
        bateria.olvidar(1)
    # r (bloqueado) -> borrar las tarjetas que llevamos (reset del decodificador sin castigo)
    elif tecla == ord('r'):
        desbloqueo.olvidar()
    # d -> abrir/cerrar la ventana de las máscaras
    elif tecla == ord('d'):
        ver_mascaras = not ver_mascaras
        if not ver_mascaras:
            cv2.destroyWindow('Mascaras: color | MOG2 | final')

# 3. AL SALIR: liberamos la cámara y cerramos las ventanas
cam.cerrar()
cv2.destroyAllWindows()
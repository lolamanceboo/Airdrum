"""
OBJETIVO

AirDrum completo: junta todas las piezas en el bucle principal.

    cámara -> detección -> tracker (Kalman o partículas) -> desbloqueo (bloqueado) o batería (desbloqueado) -> salida de vídeo

    1) Empieza BLOQUEADO: hay que chocar las baquetas por encima de la cabeza en el orden de la contraseña
    2) Al acertar -> ACCESO CONCEDIDO y la batería empieza a sonar

Teclas: q = salir   k = cambiar entre Kalman y filtro de partículas   b = volver a bloquear
"""

import time
from collections import deque
import cv2
from camara import Camara, abrir_ventana, mostrar
from deteccion import Detector
from kalman import TrackerKalman, actualizar_trackers
from particulas import TrackerParticulas
from desbloqueo import Desbloqueo
from bateria import Bateria, dibujar_baqueta, BLANCO, AA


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
usar_particulas = False                          # empezamos con Kalman (es el tracker obligatorio)
trackers = crear_trackers(usar_particulas)
estelas = [deque(maxlen=12), deque(maxlen=12)]   # últimas 12 posiciones de cada baqueta: al añadir la 13ª, la más vieja sale sola
frames, fps, t0 = 0, 0, time.time()              # para calcular los FPS
abrir_ventana('AirDrum')

# 2. BUCLE PRINCIPAL: una vuelta por frame (60 por segundo)
while True:
    frame = cam.leer()           # frame sin distorsión, girado y en espejo
    if frame is None:
        break

    # 2.1 DETECCIÓN (MOG2 + color) Y SEGUIMIENTO (Kalman o partículas)
    bolas = detector.procesar(frame)          # hasta 2 bolas, sin saber cuál es cuál
    actualizar_trackers(trackers, bolas)      # asigna cada detección a su tracker y corrige

    # 2.2 ¿QUÉ POSICIONES SON FIABLES? Dos umbrales:
    #   - más de 3 frames sin ver la bola (≈ 50 ms) -> no se usa: ni se dibuja ni puede tocar
    #     (una predicción a ciegas más larga podría hacer sonar un instrumento sin haberlo golpeado)
    #   - más de 15 -> el tracker se da por perdido (eso lo decide t.perdido())
    posiciones = []
    for i, t in enumerate(trackers):
        if t.perdido() or t.frames_sin_ver > 3:
            posiciones.append(None)
            estelas[i].clear()        # para no dibujar una línea que salte cuando reaparezca
            bateria.olvidar(i)        # para que no haya un golpe falso al reaparecer
        else:
            posiciones.append(t.estado())     # (x, y, vx, vy)

    # 2.3 MÁQUINA DE ESTADOS: bloqueado o desbloqueado
    # Si está desbloqueado -> dibujamos la batería y cada baqueta visible puede golpear
    if desbloqueo.abierto:
        bateria.dibujar(frame)
        for i, pos in enumerate(posiciones):
            if pos is not None:
                bateria.actualizar(i, *pos)       # *pos desempaqueta (x, y, vx, vy) en 4 argumentos
    # Si está bloqueado -> la batería ni se dibuja ni suena: solo miramos si hay choques
    else:
        p1 = posiciones[0][:2] if posiciones[0] else None     # [:2] = solo (x, y): el desbloqueo no necesita la velocidad
        p2 = posiciones[1][:2] if posiciones[1] else None
        desbloqueo.actualizar(p1, p2)
    desbloqueo.dibujar(frame)                     # SIEMPRE: también pinta el recuadro de ACCESO CONCEDIDO

    # 2.4 SALIDA DE VÍDEO
    # Bounding box de cada bola detectada
    for b in bolas:
        x, y, w, h = b['caja']
        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 1, AA)

    # Baquetas: partículas (si se usan), estela, punta y flecha de velocidad.
    # Se dibujan DESPUÉS de la batería para que queden por encima
    for i, pos in enumerate(posiciones):
        if pos is None:
            continue
        # Con partículas dibujamos cada una como un punto amarillo: se ve la nube de hipótesis,
        # que se concentra cuando la bola se ve y se dispersa cuando se pierde
        if usar_particulas:
            for px, py in trackers[i].p[:, :2]:       # columnas x e y de las 300 partículas
                cv2.circle(frame, (int(px), int(py)), 1, (0, 255, 255), -1)
        estelas[i].append(pos[:2])
        dibujar_baqueta(frame, estelas[i], *pos)

    # FPS (contamos frames y cada segundo dividimos entre el tiempo) y tracker que estamos usando.
    # 'Particulas' sin tilde: las fuentes de putText solo dibujan ASCII
    frames += 1
    if time.time() - t0 >= 1:
        fps, frames, t0 = frames / (time.time() - t0), 0, time.time()
    nombre = 'Particulas' if usar_particulas else 'Kalman'
    cv2.putText(frame, f'FPS: {fps:.0f}   {nombre}', (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, BLANCO, 2, AA)
    mostrar('AirDrum', frame)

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
    elif tecla == ord('b'):
        desbloqueo = Desbloqueo()
        bateria.olvidar(0)       # que al volver a desbloquear no se compare con posiciones viejas
        bateria.olvidar(1)

# 3. AL SALIR: liberamos la cámara y cerramos las ventanas
cam.cerrar()
cv2.destroyAllWindows()

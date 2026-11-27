# main.py
# AirDrum completo:
#   1) empieza BLOQUEADO: hay que chocar las baquetas por encima de la cabeza en el orden de la contraseña
#   2) al acertar -> ACCESO CONCEDIDO y la batería empieza a sonar
#   3) con la tecla m: modo ritmo (minijuego tipo Guitar Hero, ritmo.py)
# Teclas:  q = salir   k = cambiar entre Kalman y filtro de partículas   b = volver a bloquear
#          m = tocar libre / modo ritmo   (en el modo ritmo: 1, 2, 3 = canción   r = repetir)

import time
from collections import deque
import cv2
import config
from camara import Camara, abrir_ventana, mostrar
from deteccion import Detector
from kalman import TrackerKalman, actualizar_trackers
from particulas import TrackerParticulas
from desbloqueo import Desbloqueo
from bateria import Bateria, dibujar_baqueta, BLANCO, AA
from ritmo import Ritmo


def crear_trackers(usar_particulas):
    """Dos trackers (uno por baqueta) del tipo elegido."""
    if usar_particulas:
        return [TrackerParticulas(), TrackerParticulas()]
    return [TrackerKalman(), TrackerKalman()]


cam = Camara()
detector = Detector()
bateria = Bateria(n_baquetas=2)
desbloqueo = Desbloqueo()
ritmo = Ritmo()
aviso_hasta = 0.0           # hasta cuándo se enseña el aviso de 'desbloquea primero'
modo_ritmo = False          # False = tocar libre, True = minijuego de ritmo
usar_particulas = False
trackers = crear_trackers(usar_particulas)
estelas = [deque(maxlen=12), deque(maxlen=12)]   # últimas posiciones de cada baqueta
frames, fps, t0 = 0, 0, time.time()
abrir_ventana('AirDrum')
print('AirDrum con modo ritmo: desbloquea y pulsa m (con la ventana del juego seleccionada)')

while True:
    frame = cam.leer()
    if frame is None:
        break

    # Detección (MOG2 + color) y seguimiento (Kalman o partículas)
    bolas = detector.procesar(frame)
    actualizar_trackers(trackers, bolas)

    # Posición de cada baqueta (None si está perdida)
    posiciones = []
    for i, t in enumerate(trackers):
        if t.perdido() or t.frames_sin_ver > 3:
            posiciones.append(None)
            estelas[i].clear()
            bateria.olvidar(i)
        else:
            posiciones.append(t.estado())

    if desbloqueo.abierto:
        # Desbloqueado: batería (y, en el modo ritmo, cada golpe se lo pasamos al minijuego)
        for i, pos in enumerate(posiciones):
            if pos is not None:
                golpe = bateria.actualizar(i, *pos)
                if modo_ritmo and golpe is not None:
                    ritmo.golpe(golpe)
        if modo_ritmo:
            ritmo.actualizar(bateria)
        bateria.dibujar(frame)
        if modo_ritmo:
            ritmo.dibujar(frame)
    else:
        # Bloqueado: solo miramos si hay choques
        p1 = posiciones[0][:2] if posiciones[0] else None
        p2 = posiciones[1][:2] if posiciones[1] else None
        desbloqueo.actualizar(p1, p2)
    desbloqueo.dibujar(frame)

    # Bounding box de cada bola detectada
    for b in bolas:
        x, y, w, h = b['caja']
        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 1, AA)

    # Baquetas: partículas (si se usan), estela, punta y flecha de velocidad
    for i, pos in enumerate(posiciones):
        if pos is None or (modo_ritmo and ritmo.terminado):     # en la pantalla final no tapamos el texto
            continue
        if usar_particulas:
            for px, py in trackers[i].p[:, :2]:
                cv2.circle(frame, (int(px), int(py)), 1, (0, 255, 255), -1)
        estelas[i].append(pos[:2])
        dibujar_baqueta(frame, estelas[i], *pos)

    # FPS y tracker que estamos usando
    frames += 1
    if time.time() - t0 >= 1:
        fps, frames, t0 = frames / (time.time() - t0), 0, time.time()
    nombre = 'Particulas' if usar_particulas else 'Kalman'
    cv2.putText(frame, f'FPS: {fps:.0f}   {nombre}', (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, BLANCO, 2, AA)
    if time.time() < aviso_hasta:
        cv2.putText(frame, 'Desbloquea primero para el modo ritmo', (90, 240), cv2.FONT_HERSHEY_DUPLEX, 0.8, (0, 0, 0), 4, AA)
        cv2.putText(frame, 'Desbloquea primero para el modo ritmo', (90, 240), cv2.FONT_HERSHEY_DUPLEX, 0.8, (0, 200, 255), 2, AA)
    mostrar('AirDrum', frame)

    tecla = cv2.waitKey(1) & 0xFF
    if tecla == ord('q'):
        break
    elif tecla == ord('k'):      # cambiar de tracker: empezamos de cero con el otro
        usar_particulas = not usar_particulas
        trackers = crear_trackers(usar_particulas)
    elif tecla in (ord('m'), ord('M')) and not desbloqueo.abierto:   # el modo ritmo solo se puede desbloqueado
        aviso_hasta = time.time() + 2
    elif tecla in (ord('m'), ord('M')):              # cambiar entre tocar libre y el modo ritmo
        modo_ritmo = not modo_ritmo
        if modo_ritmo:
            ritmo.empezar()
        else:
            ritmo.parar()
    elif modo_ritmo and tecla in (ord('1'), ord('2'), ord('3')):   # elegir canción
        ritmo.empezar(min(tecla - ord('1'), len(config.CANCIONES) - 1))
    elif modo_ritmo and tecla == ord('r'):            # repetir la canción
        ritmo.empezar()
    elif tecla == ord('b'):      # volver a bloquear (para enseñar el desbloqueo otra vez)
        modo_ritmo = False
        ritmo.parar()
        desbloqueo = Desbloqueo()
        bateria.olvidar(0)       # que al volver a desbloquear no se compare con posiciones viejas
        bateria.olvidar(1)

cam.cerrar()
cv2.destroyAllWindows()

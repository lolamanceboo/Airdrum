"""
OBJETIVO

Tracker: seguir cada bola con un filtro de Kalman (como en el Lab 5). La detección da una posición
con ruido, a veces no da nada y nunca da la velocidad. Kalman combina dos fuentes de información:

    el MODELO (dónde debería estar la bola si sigue a la misma velocidad) + la MEDIDA (dónde la ha visto la detección)

y las mezcla según cuánto se fía de cada una (Q y R). Así conseguimos:
    - una posición suave (sin el temblor de la detección)
    - la velocidad, que la batería necesita para el golpe y el volumen
    - seguir la bola aunque no se vea unos frames
    - saber qué bola es cada una (asignando cada detección a la predicción más cercana)

    estado = (x, y, vx, vy)  -> posición y velocidad (en píxeles por frame)
    medida = (x, y)          -> solo medimos la posición (el centro que da deteccion.py)
"""

import cv2
import numpy as np
import config


class TrackerKalman:
    def __init__(self):
        self.kf = cv2.KalmanFilter(4, 2)   # 4 variables de estado (x, y, vx, vy) y 2 de medida (x, y)

        # Matriz de transición A: modelo de VELOCIDAD CONSTANTE con Δt = 1 frame
        #       x' = x + vx     y' = y + vy     vx' = vx     vy' = vy
        # No usamos aceleración constante: el golpe es un cambio brusco que ningún modelo simple predice, lo absorbe Q
        self.kf.transitionMatrix = np.array([[1, 0, 1, 0],
                                             [0, 1, 0, 1],
                                             [0, 0, 1, 0],
                                             [0, 0, 0, 1]], np.float32)

        # Matriz de medida H: de todo el estado solo medimos x e y. La velocidad NO se mide:
        # Kalman la deduce de cómo cambia la posición de un frame a otro
        self.kf.measurementMatrix = np.array([[1, 0, 0, 0],
                                              [0, 1, 0, 0]], np.float32)

        # Ruidos (matrices diagonales: los errores en x y en y son independientes). Lo que importa es la proporción Q/R:
        #       Q (ruido de proceso, 1): cuánto puede fallar el modelo -> más alto = sigue mejor los golpes, pero tiembla más
        #       R (ruido de medida, 4):  varianza de la detección (σ ≈ 2 px) -> más alto = suaviza más, pero va con retraso
        self.kf.processNoiseCov = config.KALMAN_Q * np.eye(4, dtype=np.float32)
        self.kf.measurementNoiseCov = config.KALMAN_R * np.eye(2, dtype=np.float32)

        self.iniciado = False      # todavía no ha visto la bola
        self.frames_sin_ver = 0    # frames seguidos sin detección (para saber si se ha perdido)

    # 1. PREDECIR: dónde estará la bola en este frame, ANTES de mirar la detección
    def predecir(self):
        """
        Aplica x⁻ = A·x  y  P⁻ = A·P·Aᵀ + Q. Devuelve la posición predicha (x, y), o None si aún no ha empezado.
        """
        if not self.iniciado:
            return None            # sin haber visto la bola no hay nada que predecir
        p = self.kf.predict()      # devuelve el estado predicho como columna 4x1
        return float(p[0, 0]), float(p[1, 0])   # solo x e y: es lo que se usa para asignar las detecciones

    # 2. CORREGIR con la detección
    def corregir(self, medida):
        """
        Corrige con la posición medida (x, y), o no hace nada si medida es None (bola no vista).
        """
        # Si no hemos visto la bola en este frame -> no corregimos. predict() ya dejó la predicción en statePost,
        #         así que la bola sigue avanzando con su última velocidad (y P, la incertidumbre, va creciendo)
        if medida is None:
            self.frames_sin_ver += 1
            return

        z = np.array([[medida[0]], [medida[1]]], np.float32)    # la medida como columna 2x1 (lo que pide OpenCV)

        # Si es la primera vez que la vemos -> empezamos justo en la medida y con velocidad 0 (aún no sabemos hacia dónde va)
        #         Si no, empezaría en (0, 0) y tardaría muchos frames en llegar a la bola
        if not self.iniciado:
            self.kf.statePost = np.array([[medida[0]], [medida[1]], [0], [0]], np.float32)
            self.kf.errorCovPost = np.eye(4, dtype=np.float32)    # incertidumbre inicial P = I
            self.iniciado = True

        # Si ya la seguíamos -> corrección: K = P⁻Hᵀ(HP⁻Hᵀ + R)⁻¹,  x = x⁻ + K(z − Hx⁻),  P = (I − KH)P⁻
        #         z − Hx⁻ es la innovación: lo que la medida dice que no esperábamos
        else:
            self.kf.correct(z)
        self.frames_sin_ver = 0

    # 3. ESTIMAR: la mejor estimación actual del estado
    def estado(self):
        """
        Devuelve (x, y, vx, vy) estimados.
        """
        s = self.kf.statePost
        return float(s[0, 0]), float(s[1, 0]), float(s[2, 0]), float(s[3, 0])

    # 4. ¿SE HA PERDIDO? Si no ha empezado o lleva más de 15 frames sin ver la bola (0,25 s a 60 FPS):
    #    después de tanto tiempo prediciendo a ciegas la estimación ya no es fiable
    def perdido(self):
        return not self.iniciado or self.frames_sin_ver > config.MAX_FRAMES_PERDIDA

    # Empezar de cero (cuando la bola se pierde y vuelve a aparecer)
    def reiniciar(self):
        self.__init__()


# 5. ASOCIACIÓN DE DATOS: ¿qué detección es de qué baqueta?
def actualizar_trackers(trackers, bolas):
    """
    Un paso de seguimiento para todos los trackers (sirve igual para Kalman y para partículas).
    El detector devuelve hasta 4 manchas (las 2 bolas y quizá algo de ruido) SIN decir cuál es cuál (y el orden cambia de un frame a otro).
    Si las asignáramos por orden, las baquetas se intercambiarían y saldrían velocidades absurdas (golpes falsos).
    """
    # 5.1 Todos los trackers predicen dónde estará su bola
    predicciones = [t.predecir() for t in trackers]
    libres = list(range(len(bolas)))   # índices de las detecciones todavía sin asignar

    # 5.2 PRIMERA PASADA: los trackers que van bien (han visto su bola hace 3 frames o menos) eligen primero,
    #     para que un tracker perdido no les "robe" su detección
    for i, t in enumerate(trackers):
        if t.perdido() or t.frames_sin_ver > 3:
            continue                   # estos van en la segunda pasada
        if not libres:                 # no queda ninguna detección: este frame no ha visto su bola
            t.corregir(None)
            continue
        # Distancia de su PREDICCIÓN a cada detección libre: si la bola va rápida, la predicción ya está
        # adelantada y se parece más a donde aparece la bola que su última posición
        px, py = predicciones[i]
        distancias = [np.hypot(bolas[j]['centro'][0] - px, bolas[j]['centro'][1] - py) for j in libres]   # raíz(dx² + dy²)
        k = int(np.argmin(distancias))                 # la más cercana
        # Puerta de validación: solo si está a menos de 80 px. Si está más lejos será la otra bola o ruido
        if distancias[k] < config.DIST_MAX_ASIGNACION:
            t.corregir(bolas[libres[k]]['centro'])
            libres.pop(k)              # ya está cogida: nadie más la puede usar
        else:
            t.corregir(None)

    # 5.3 SEGUNDA PASADA: los trackers perdidos (o sin empezar, o que llevan más de 3 frames sin ver su bola)
    #     se reinician con las detecciones que sobren. Así, si la bola reaparece lejos de la predicción
    #     (por ejemplo, tras un golpe muy rápido), la recuperamos enseguida en vez de esperar 15 frames
    for t in trackers:
        if t.perdido() or t.frames_sin_ver > 3:
            if libres:
                t.reiniciar()
                t.corregir(bolas[libres.pop(0)]['centro'])
            else:
                t.corregir(None)


# PRUEBA: python kalman.py
# Para probar este archivo solo (sin desbloqueo ni batería): detección + seguimiento de las dos bolas.
# Esperamos ver:
#   - rectángulo verde = bounding box de la detección; círculo de color = posición que da Kalman
#   - el círculo dentro de la caja, sin temblar, y la flecha (velocidad) apuntando hacia donde se mueve la bola
#   - al cruzar las baquetas, cada círculo sigue con SU color (no se intercambian)
#   - si tapamos una bola un momento, el círculo sigue avanzando unos frames y luego desaparece
# Sirve para ajustar Q y R: si el círculo tiembla, bajar Q o subir R; si va con retraso, al revés
# Teclas: q = salir
if __name__ == '__main__':
    from collections import deque
    from camara import Camara
    from deteccion import Detector

    cam = Camara()
    detector = Detector()
    trackers = [TrackerKalman(), TrackerKalman()]                # un Kalman por baqueta
    colores = [(255, 0, 255), (0, 255, 255)]                     # magenta y amarillo
    recorridos = [deque(maxlen=20), deque(maxlen=20)]            # últimas 20 posiciones de cada una

    while True:
        frame = cam.leer()
        if frame is None:
            break
        bolas = detector.procesar(frame)          # detección
        actualizar_trackers(trackers, bolas)      # seguimiento

        for b in bolas:
            x, y, w, h = b['caja']
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 1)
        for i, t in enumerate(trackers):
            if t.perdido():
                recorridos[i].clear()
                continue
            x, y, vx, vy = t.estado()
            recorridos[i].append((int(x), int(y)))
            for p, q in zip(recorridos[i], list(recorridos[i])[1:]):     # recorrido: une cada punto con el siguiente
                cv2.line(frame, p, q, colores[i], 2)
            cv2.circle(frame, (int(x), int(y)), 6, colores[i], -1)
            cv2.arrowedLine(frame, (int(x), int(y)), (int(x + 3 * vx), int(y + 3 * vy)), colores[i], 2)   # x3 para que se vea
            cv2.putText(frame, f'vy={vy:+.1f}', (int(x) + 10, int(y)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, colores[i], 1)

        cv2.imshow('Kalman', frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    cam.cerrar()
    cv2.destroyAllWindows()
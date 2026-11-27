"""
OBJETIVO

Sistema de seguridad: antes de tocar hay que desbloquear AirDrum chocando las dos baquetas
por encima de la cabeza en un orden concreto (la contraseña).

    Detección de patrones:     cada choque se clasifica según dónde ocurre -> 'I' (izquierda), 'C' (centro) o 'D' (derecha)
    Extracción de información: decodificador con memoria que guarda hasta 4 choques y al cuarto los compara con la contraseña 
                                -> si coinciden se desbloquea
                                -> si no, se bloquea unos segundos y se borra
"""

import time          
import cv2
import numpy as np
import config        


class Desbloqueo:
    def __init__(self):
        self.memoria = []            # MEMORIA del decodificador: zonas de los choques que llevamos, p. ej. ['I', 'C']
        self.abierto = False         # True cuando se ha acertado la contraseña
        self.separadas = True        # las baquetas se han separado desde el último choque (para no contar dos veces el mismo)
        self.ultimo_choque = 0.0     # instante del último choque (para borrar la memoria si pasa mucho tiempo)
        self.bloqueado_hasta = 0.0   # instante hasta el que está bloqueado tras fallar
        self.mensaje = ''            # texto que se enseña en pantalla

    # 1. DETECCIÓN DE PATRONES: ¿en qué zona ha sido el choque?
    def zona(self, x):
        """
        Dividimos el ancho de la imagen (640 px) en tres tercios y miramos en cuál está x.
        Responde a "si hubiera un choque en esta x, ¿en qué tercio estaría?" 
        """
        if x < config.ANCHO / 3:          # de 0 a 213 px
            return 'I'
        if x < 2 * config.ANCHO / 3:      # de 213 a 427 px
            return 'C'
        return 'D'                        # de 427 a 640 px

    # 2. EXTRACCIÓN DE INFORMACIÓN: decodificador con memoria 
    def actualizar(self, p1, p2):
        """
        Se llama en cada frame (60 veces por segundo) con las posiciones (x, y) de las dos baquetas
        que da Kalman, o None si una se ha perdido. Devuelve True si está desbloqueado.

        Usamos Kalman y no la detección: al chocar las bolas se juntan en una sola mancha y la detección 
        pierde una, pero Kalman sigue estimando dónde está
        """
        ahora = time.time()

        # 2.1 DISTANCIA ENTRE LAS DOS BOLAS 

        # Si vemos las dos: 
        if p1 is not None and p2 is not None:
            distancia = np.hypot(p1[0] - p2[0], p1[1] - p2[1]) # Pitágoras: raíz(dx² + dy²)
            # Si están a más de 90 px, el choque anterior ya ha terminado: el siguiente sí contará
            if distancia > config.DIST_SEPARAR:
                self.separadas = True

        # Si falta una: 
        else:
            distancia = None # no puede haber choque

        # 2.2 ESTADO DEL DECODIFICADOR 

        #  Si está abierto o está bloqueado por haber fallado -> no hacemos caso a nada 
        if self.abierto or ahora < self.bloqueado_hasta:
            return self.abierto 

        # Si llevamos algún choque apuntado pero el último fue hace más de 4 s -> borramos la memoria 
        if self.memoria and ahora - self.ultimo_choque > config.TIEMPO_RESET:
            self.memoria = []
            self.mensaje = 'Tiempo agotado'

        # Si falta una baqueta -> no seguimos mirando 
        if distancia is None:
            return False

        # 2.3 ¿HAY UN CHOQUE NUEVO? Condiciones: 
        #   - las dos bolas por encima de la línea Y_CHOQUE (en la imagen la y crece hacia abajo, así que "por encima" es una y más pequeña)
        #   - a menos de 50 px una de otra 
        #   - se habían separado desde el último choque 
        arriba = p1[1] < config.Y_CHOQUE and p2[1] < config.Y_CHOQUE
        if distancia < config.DIST_CHOQUE and arriba and self.separadas:
            self.separadas = False        # mientras sigan juntas, no se vuelve a contar
            self.ultimo_choque = ahora    # apuntamos cuándo ha sido
            # apuntamos en la memoria la zona del punto medio entre las dos bolas 
            self.memoria.append(self.zona((p1[0] + p2[0]) / 2))
            self.mensaje = ''

            # 2.4 AL CUARTO CHOQUE, COMPARAR CON LA CONTRASEÑA 
            if len(self.memoria) == len(config.CONTRASENA):
                if self.memoria == config.CONTRASENA:
                    self.abierto = True                                       # acierto -> se desbloquea la batería
                    self.mensaje = 'DESBLOQUEADO'
                else:
                    self.bloqueado_hasta = ahora + config.TIEMPO_BLOQUEO      # fallo -> bloqueado 3 s 
                    self.mensaje = 'Contrasena incorrecta'
                self.memoria = []                                             # en los dos casos se borra la memoria 

        return self.abierto
    

    # 3. SALIDA DE VÍDEO
    def dibujar(self, frame):
        # Mientras está bloqueado: la línea de "por encima de la cabeza", los tres tercios y las 4 casillas
        if not self.abierto:
            cv2.line(frame, (0, config.Y_CHOQUE), (config.ANCHO, config.Y_CHOQUE), (255, 255, 0), 1)
            for x in (config.ANCHO // 3, 2 * config.ANCHO // 3):
                cv2.line(frame, (x, 0), (x, config.Y_CHOQUE), (255, 255, 0), 1)

            # 4 casillas arriba a la izquierda: las que llevamos se rellenan con la letra de su zona
            for k in range(len(config.CONTRASENA)):
                x0 = 15 + k * 45
                cv2.rectangle(frame, (x0, 45), (x0 + 35, 80), (255, 255, 255), 2)
                if k < len(self.memoria):
                    cv2.putText(frame, self.memoria[k], (x0 + 9, 72), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

        # Recuadro arriba a la derecha con el estado:
        #   verde = ACCESO CONCEDIDO | rojo = BLOQUEADO con la cuenta atrás | naranja = esperando choques
        if self.abierto:
            texto, color = 'ACCESO CONCEDIDO', (0, 255, 0)
        elif time.time() < self.bloqueado_hasta:
            texto, color = f'BLOQUEADO {self.bloqueado_hasta - time.time():.0f} s', (0, 0, 255)
        else:
            texto, color = self.mensaje or 'BLOQUEADO', (0, 165, 255)
        (w, h), _ = cv2.getTextSize(texto, cv2.FONT_HERSHEY_DUPLEX, 0.6, 1)
        x0 = config.ANCHO - w - 25
        cv2.rectangle(frame, (x0, 12), (x0 + w + 14, 22 + h + 10), color, 2)
        cv2.putText(frame, texto, (x0 + 7, 22 + h), cv2.FONT_HERSHEY_DUPLEX, 0.6, color, 1, cv2.LINE_AA)


# PRUEBA: python desbloqueo.py
# Para probar este archivo solo (sin la batería) hacemos tres intentos con la contraseña I, C, D, C:
#   1) Chocamos mal a propósito -> al cuarto sale BLOQUEADO 3 s y se borran las casillas
#   2) Chocamos dos veces y esperamos más de 4 s -> sale 'Tiempo agotado' y se borran las casillas
#   3) Chocamos bien -> sale ACCESO CONCEDIDO
# Además comprobamos que dejar las baquetas juntas arriba cuenta como UN solo choque, no como muchos.
# Teclas: q = salir 
if __name__ == '__main__':
    from camara import Camara, abrir_ventana, mostrar
    from deteccion import Detector
    from kalman import TrackerKalman, actualizar_trackers

    cam = Camara()
    detector = Detector()
    trackers = [TrackerKalman(), TrackerKalman()] # un Kalman por baqueta
    desbloqueo = Desbloqueo()
    abrir_ventana('Desbloqueo')

    while True:
        frame = cam.leer()
        if frame is None:
            break
        bolas = detector.procesar(frame)  # detección 
        actualizar_trackers(trackers, bolas) # seguimiento 

        # Posición de cada baqueta según Kalman (None si está perdida) y un círculo en cada una
        posiciones = []
        for t in trackers:
            if t.perdido() or t.frames_sin_ver > 5:
                posiciones.append(None)
            else:
                x, y, vx, vy = t.estado()
                posiciones.append((x, y))
                cv2.circle(frame, (int(x), int(y)), 6, (255, 0, 255), -1)

        desbloqueo.actualizar(posiciones[0], posiciones[1])
        desbloqueo.dibujar(frame)
        mostrar('Desbloqueo', frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    cam.cerrar()
    cv2.destroyAllWindows()
"""
OBJETIVO

La batería: detectar los golpes de cada baqueta, hacer sonar el instrumento y dibujarlo todo.

    Golpe a un TAMBOR   = la bola atraviesa el parche de arriba a abajo, y lo bastante rápido
    Golpe a un PLATILLO = la bola se mueve rápido (en cualquier dirección menos hacia arriba) dentro de la franja
                          del platillo: todo lo que queda a la izquierda del Tom 1 o a la derecha del Tom 2.
                          Después suena otra vez cuando la baqueta frena o sube y vuelve a golpear
    Volumen = depende de la velocidad vertical (vy) que da Kalman

Usamos la velocidad de Kalman y no la detección: calcular la velocidad restando posiciones de la detección
sería muy ruidoso (un temblor de 2 px se leería como velocidad).
"""

import os
import time
import cv2
import numpy as np
import pygame
import config


class Bateria:
    def __init__(self, n_baquetas=2):
        # 1. PREPARAR EL SONIDO con pygame.mixer: play() NO bloquea (el sonido va en otro hilo),
        #    así el vídeo no se congela mientras suena un instrumento
        pygame.mixer.init(frequency=44100,   # muestras por segundo (calidad CD)
                          size=-16,          # 16 bits con signo
                          channels=1,        # mono: para golpes de batería no hace falta estéreo
                          buffer=512)        # buffer pequeño = menos retraso: 512/44100 ≈ 12 ms. Lo fijamos aunque en pygame 2 ya es el valor por defecto (en versiones antiguas era 4096 ≈ 93 ms, y se nota)
        pygame.mixer.set_num_channels(16)    # hasta 16 sonidos a la vez: si suena el platillo y damos al charles, no se corta

        # Cargamos todos los .wav UNA vez al empezar (cargarlos en el golpe añadiría retraso).
        # Mismo orden que config.INSTRUMENTOS: el instrumento k suena con self.sonidos[k]
        self.sonidos = [sonido_mas_fuerte(os.path.join(config.CARPETA_SONIDOS, ins['sonido']))
                        for ins in config.INSTRUMENTOS]

        # MEMORIA entre un frame y el siguiente
        self.ultimo_golpe_instrumento = [0.0] * len(config.INSTRUMENTOS)   # cuándo sonó cada instrumento (para iluminarlo)
        self.y_anterior = [None] * n_baquetas                              # y de cada baqueta en el frame anterior (para ver si cruza el parche)
        self.x_anterior = [None] * n_baquetas                              # x en el frame anterior (para ver si entra en un platillo)
        self.platillo_listo = [True] * n_baquetas                          # True: el próximo movimiento rápido en un platillo suena
        self.bajando = [False] * n_baquetas                                # bajaba rápido sin haber sonado (solo para el diagnóstico)
        self.ultimo_golpe_baqueta = [0.0] * n_baquetas                     # cuándo golpeó cada baqueta (para no contar golpes dobles)

    # 2. DETECTAR EL GOLPE
    def actualizar(self, i, x, y, vx, vy):
        """
        Se llama en cada frame con el estado de la baqueta i que da el tracker.
        Mira si acaba de atravesar un parche hacia abajo. Si es así, suena y devuelve el índice del instrumento.
        """
        ahora = time.time()
        y_antes, x_antes = self.y_anterior[i], self.x_anterior[i]
        self.y_anterior[i], self.x_anterior[i] = y, x   # apuntamos la posición actual ANTES de cualquier return
        # Diagnóstico: la baqueta bajaba rápido y se ha parado o da la vuelta sin haber sonado
        if vy >= config.VEL_GOLPE:
            self.bajando[i] = True
        elif vy <= 0.5 and self.bajando[i]:
            self.bajando[i] = False
            if ahora - self.ultimo_golpe_baqueta[i] > 0.2 and platillo_en(x, y) is None:   # en un platillo no aplica
                diagnostico_corto(x, y)

        # 2.1 ¿ES UN GOLPE?
        #   - y_antes is None: primer frame de la baqueta (o se acaba de recuperar) -> no hay con qué comparar
        #   - vy < 4 px/frame: está quieta, va lenta o SUBE (en la imagen la y crece hacia abajo, así que bajar es vy > 0)
        #     -> así no suena al apoyar la baqueta despacio ni al levantarla
        if y_antes is None:
            return None

        # 2.0 PLATILLOS: su zona es una FRANJA entera (a la izquierda del Tom 1 o a la derecha del Tom 2), no solo
        #     su dibujo, y se pueden golpear de lado, en diagonal o desde arriba. Regla:
        #       - SUENA si la baqueta está en la franja y va rápida (rapidez = raíz(vx² + vy²) >= VEL_GOLPE),
        #         en cualquier dirección menos hacia arriba (al levantar la baqueta no suena)
        #       - después NO vuelve a sonar hasta que la baqueta frena (al final del golpe se para un instante),
        #         sube o sale de la franja. Así un golpe = un sonido, aunque la bola pase varios frames rápida en la franja
        rapidez = np.hypot(vx, vy)
        k = platillo_en(x, y)                    # índice del platillo en cuya franja está la bola, o None
        if k is None or rapidez < config.VEL_GOLPE / 2 or vy < -config.VEL_GOLPE / 2:
            self.platillo_listo[i] = True        # fuera, frenada o subiendo: lista para el siguiente golpe
        if k is not None:
            if (self.platillo_listo[i] and rapidez >= config.VEL_GOLPE and vy > -config.VEL_GOLPE / 2
                    and ahora - self.ultimo_golpe_baqueta[i] >= config.TIEMPO_ENTRE_GOLPES):
                self.sonar(k, volumen_golpe(rapidez))
                self.ultimo_golpe_baqueta[i] = ahora
                self.platillo_listo[i] = False
                print(f'Baqueta {i}: {config.INSTRUMENTOS[k]["nombre"]} en ({x:.0f}, {y:.0f}) a {rapidez:.1f} px/frame')
                return k
            return None                          # en la franja de un platillo no hay tambores: no seguimos mirando

        if vy < config.VEL_GOLPE:
            diagnostico(i, x, y_antes, y, f'demasiado lento (vy = {vy:.1f}, hace falta {config.VEL_GOLPE:.0f})')
            return None

        # 2.2 ANTIRREBOTE: si esta baqueta ha golpeado hace menos de 0,12 s, no cuenta
        #     (evita que suene dos veces porque la bola oscile alrededor de la línea del parche)
        if ahora - self.ultimo_golpe_baqueta[i] < config.TIEMPO_ENTRE_GOLPES:
            diagnostico(i, x, y_antes, y, 'antirrebote (golpeó hace menos de 0,12 s)')
            return None

        # 2.3 ¿HA CRUZADO EL PARCHE DE ALGÚN INSTRUMENTO? Condiciones:
        #   - abs(x - cx) <= ancho: está horizontalmente dentro del instrumento (ancho = semieje de la elipse)
        #   - y_antes < cy <= y: en el frame anterior estaba por ENCIMA del parche y ahora en él o por debajo
        # Cruzar una línea es un evento que pasa una vez. Estar dentro de la elipse del instrumento duraría varios frames (sonaría
        # repetido) y, a 20 px/frame, la bola podría saltarse la elipse (16 px de alto) sin caer nunca dentro.
        # Tampoco esperamos a que la baqueta frene.
        candidatos = [k for k, ins in enumerate(config.INSTRUMENTOS)
                      if ins['tipo'] == 'tambor' and abs(x - ins['centro'][0]) <= ins['ancho'] + config.MARGEN_TAMBOR_X
                      and y_antes < ins['centro'][1] <= y]
        if not candidatos:
            diagnostico(i, x, y_antes, y, None)
            return None

        # 2.4 Si en el mismo frame cruza dos parches (no debería pasar: en config ningún instrumento se solapa en x),
        #     suena el que tiene la bola más CENTRADA (distancia al centro dividida entre su semieje: 0 = centro, 1 = borde).
        #     Antes ganaba siempre el primero de la lista, aunque la bola estuviera en su borde
        k = min(candidatos, key=lambda k: abs(x - config.INSTRUMENTOS[k]['centro'][0]) / config.INSTRUMENTOS[k]['ancho'])

        # 2.5 Volumen según la velocidad: lento -> flojo, rápido -> fuerte.
        #     Recta que va de VOLUMEN_MINIMO (golpe justo a VEL_GOLPE, el más lento que cuenta) a 1 (a VEL_MAXIMA o más):
        #         fuerza = (vy - VEL_GOLPE) / (VEL_MAXIMA - VEL_GOLPE)      -> 0 el más lento, 1 el más rápido
        #         volumen = VOLUMEN_MINIMO + (1 - VOLUMEN_MINIMO) * fuerza
        #     Ej. con VEL_GOLPE = 4, VEL_MAXIMA = 20 y VOLUMEN_MINIMO = 0.1:  vy = 4 -> 0.1 | vy = 12 -> 0.55 | vy >= 20 -> 1
        self.sonar(k, volumen_golpe(vy))
        self.ultimo_golpe_baqueta[i] = ahora          # para el antirrebote
        print(f'Baqueta {i}: {config.INSTRUMENTOS[k]["nombre"]} en ({x:.0f}, {y:.0f}) a {vy:.1f} px/frame')   # útil para contar golpes
        return k                                      # un golpe solo hace sonar UN instrumento

    def sonar(self, k, volumen):
        """
        Hace sonar el instrumento k y lo apunta para que se ilumine.
        """
        # El volumen se pone en el CANAL de este golpe y no en el sonido: si no, un golpe flojo bajaría también
        # el volumen de un golpe fuerte anterior que todavía está sonando (p. ej. el platillo, que dura 1,5 s)
        canal = self.sonidos[k].play()
        if canal is not None:
            canal.set_volume(volumen)
        self.ultimo_golpe_instrumento[k] = time.time()

    # 3. OLVIDAR: la baqueta i se ha perdido
    def olvidar(self, i):
        """
        Borramos su y anterior. Si no, al reaparecer (p. ej. desaparece arriba en y = 100 y vuelve abajo en y = 400)
        parecería que ha cruzado todos los parches de golpe -> golpe falso.
        """
        self.y_anterior[i] = None
        self.x_anterior[i] = None
        self.bajando[i] = False
        self.platillo_listo[i] = True

    # 4. SALIDA DE VÍDEO: la batería
    def dibujar(self, frame):
        """
        Batería de cristal blanca. Solo el instrumento que acaba de sonar brilla en neón de su color.
        frame puede ser la imagen de 640x480 o la VISTA agrandada (main.py dibuja al doble para que se vea nítido):
        las funciones de dibujo escalan las coordenadas solas.
        """
        ahora = time.time()
        golpeados = [ahora - t < config.TIEMPO_ILUMINADO for t in self.ultimo_golpe_instrumento]   # True si sonó hace menos de 0,2 s

        # 4.1 CRISTAL: OpenCV no dibuja con transparencia, así que dibujamos los instrumentos rellenos en una copia
        #     y la mezclamos con el frame: resultado = 0.15·copia + 0.85·frame -> semitransparente, se nos sigue viendo detrás
        #     Solo hace falta en la franja de abajo, donde están los instrumentos (desde y = 250): menos píxeles que mezclar
        y0 = int(250 * frame.shape[1] / config.ANCHO)
        abajo = frame[y0:]                                   # vista de la franja (cambiarla cambia frame)
        capa = frame.copy()
        for ins in config.INSTRUMENTOS:
            dibujar_instrumento(capa, ins, BLANCO, 1, BLANCO)
        cv2.addWeighted(capa[y0:], 0.15, abajo, 0.85, 0, abajo)
        for ins, golpeado in zip(config.INSTRUMENTOS, golpeados):
            if not golpeado:
                dibujar_instrumento(frame, ins, (235, 235, 235), 1, None)    # contornos finos y detalles de los que no suenan

        # 4.2 NEÓN solo en los golpeados (si no hay ninguno, no gastamos tiempo)
        if any(golpeados):
            # Halo: en una imagen negra PEQUEÑA (320x240, la mitad de 640x480) dibujamos los golpeados con líneas
            # gordas de su color (dibujar_instrumento escala solo las medidas al tamaño de la imagen)...
            pequeno = np.zeros((config.ALTO // 2, config.ANCHO // 2, 3), np.uint8)
            for ins, golpeado in zip(config.INSTRUMENTOS, golpeados):
                if golpeado:
                    dibujar_instrumento(pequeno, ins, ins['color'], 8, ins['color'])
            # ...lo difuminamos con un filtro gaussiano (σ = 4; (0, 0) = el tamaño del kernel sale de σ) y lo agrandamos
            # al tamaño de frame. Truco: como el halo es borroso, hacerlo en pequeño no se nota y es mucho más rápido
            pequeno = cv2.GaussianBlur(pequeno, (0, 0), 4)
            brillo = cv2.resize(pequeno, (frame.shape[1], frame.shape[0]))
            cv2.add(frame, brillo, frame)       # SUMAR = la luz se acumula; cv2.add satura en 255 (no vuelve a 0 como uint8)
            # Encima, el "tubo" del neón: el mismo color aclarado (media entre el color y el blanco)
            for ins, golpeado in zip(config.INSTRUMENTOS, golpeados):
                if golpeado:
                    claro = tuple(int(c * 0.5 + 127) for c in ins['color'])
                    dibujar_instrumento(frame, ins, claro, 2, None)


def sonido_mas_fuerte(ruta):
    """
    Carga un .wav y lo hace sonar más fuerte. pygame no deja poner un volumen mayor que 1, así que subimos el
    volumen de las propias muestras: las multiplicamos por GANANCIA y las pasamos por tanh, que "aplasta" los picos
    para que no se pasen de 1 (si los cortásemos a lo bruto se oiría distorsionado). Así el golpe fuerte suena
    mucho más alto y el flojo, que es una fracción de él, también se oye mejor.
    """
    sonido = pygame.mixer.Sound(ruta)
    muestras = pygame.sndarray.array(sonido).astype(np.float32) / 32768        # de enteros a valores entre -1 y 1
    muestras = np.tanh(config.GANANCIA * muestras) / np.tanh(config.GANANCIA)  # más fuerte, sin pasarse de 1
    return pygame.sndarray.make_sound((muestras * 32767).astype(np.int16))


def volumen_golpe(velocidad):
    """Volumen según la velocidad del golpe: recta de VOLUMEN_MINIMO (a VEL_GOLPE, el golpe más lento que cuenta)
    a 1 (a VEL_MAXIMA o más). Ej. con 4, 20 y 0.1: velocidad 4 -> 0.1 | 12 -> 0.55 | 20 o más -> 1"""
    fuerza = min(1.0, (velocidad - config.VEL_GOLPE) / (config.VEL_MAXIMA - config.VEL_GOLPE))
    return config.VOLUMEN_MINIMO + (1 - config.VOLUMEN_MINIMO) * fuerza


def platillo_en(x, y):
    """¿En la franja de qué platillo está el punto (x, y)? Devuelve su índice en config.INSTRUMENTOS, o None.
    Franja = de x_min a x_max de su 'zona' y de Y_MIN_PLATILLOS hacia abajo"""
    for k, ins in enumerate(config.INSTRUMENTOS):
        if ins['tipo'] != 'tambor':
            x_min, x_max = ins['zona']
            if x_min <= x <= x_max and y >= config.Y_MIN_PLATILLOS:
                return k
    return None


# DIAGNÓSTICO (config.DIAGNOSTICO_GOLPES = True): escribe en la consola por qué un "casi golpe" no ha sonado
def diagnostico(i, x, y_antes, y, motivo):
    """
    Si la bola acaba de cruzar hacia abajo la línea de algún instrumento (o pasa a menos de 30 px de su borde)
    y no ha sonado, dice por qué: demasiado lenta, antirrebote o fuera del instrumento (y por cuántos píxeles).
    """
    if not config.DIAGNOSTICO_GOLPES:
        return
    for ins in config.INSTRUMENTOS:
        cx, cy = ins['centro']
        if ins['tipo'] != 'tambor' or not (y_antes < cy <= y):   # los platillos tienen su propia regla
            continue                                   # no ha cruzado la línea de este instrumento
        fuera = abs(x - cx) - ins['ancho'] - config.MARGEN_TAMBOR_X   # > 0: píxeles que le faltan para estar dentro
        if fuera > 30:
            continue                                   # muy lejos: no intentaba darle a este
        if fuera > 0:
            lado = 'izquierda' if x < cx else 'derecha'
            print(f'  NO SUENA {ins["nombre"]}: fuera por {fuera:.0f} px por la {lado} (x = {x:.0f})')
        elif motivo:
            print(f'  NO SUENA {ins["nombre"]}: {motivo} (x = {x:.0f})')


def diagnostico_corto(x, y):
    """
    La baqueta ha dado la vuelta por encima de la línea de un instrumento (a menos de 50 px): se ha quedado corta.
    """
    if not config.DIAGNOSTICO_GOLPES:
        return
    for ins in config.INSTRUMENTOS:
        cx, cy = ins['centro']
        if ins['tipo'] == 'tambor' and abs(x - cx) <= ins['ancho'] + 30 and cy - 50 <= y < cy:
            print(f'  NO SUENA {ins["nombre"]}: se ha dado la vuelta {cy - y:.0f} px ANTES de la línea (x = {x:.0f}, y = {y:.0f})')


# 5. FUNCIONES DE DIBUJO
BLANCO = (255, 255, 255)
AA = cv2.LINE_AA              # antialiasing: líneas suavizadas (sin dientes de sierra)


def dibujar_instrumento(img, ins, color, grosor, relleno):
    """
    Dibuja un instrumento con un color y un grosor. relleno = color del relleno, o None para no rellenar
    (sin relleno se dibujan además los detalles finos).
    Las medidas de config están en el sistema de 640x480: las multiplicamos por e (1 en 640x480, 2 en la vista).
    """
    e = img.shape[1] / config.ANCHO
    def P(x, y):                            # punto escalado
        return int(round(x * e)), int(round(y * e))
    def L(a, b):                            # semiejes escalados
        return int(round(a * e)), int(round(b * e))
    def G(g):                               # grosor escalado
        return max(1, int(round(g * e)))

    cx, cy = ins['centro']
    a, b = ins['ancho'], ins['alto']        # semiejes de la elipse del parche

    # 5.1 TAMBOR (caja y toms): aro de arriba (elipse) + aro de abajo (media elipse) + dos laterales
    if ins['tipo'] == 'tambor':
        h = ins['cuerpo']                   # altura del cuerpo del tambor
        if relleno is not None:
            cv2.rectangle(img, P(cx - a, cy), P(cx + a, cy + h), relleno, -1)
            cv2.ellipse(img, P(cx, cy + h), L(a, b), 0, 0, 180, relleno, -1, AA)
            cv2.ellipse(img, P(cx, cy), L(a, b), 0, 0, 360, relleno, -1, AA)
        cv2.ellipse(img, P(cx, cy), L(a, b), 0, 0, 360, color, G(grosor), AA)          # aro de arriba
        cv2.ellipse(img, P(cx, cy + h), L(a, b), 0, 0, 180, color, G(grosor), AA)      # aro de abajo (solo la mitad de delante)
        cv2.line(img, P(cx - a, cy), P(cx - a, cy + h), color, G(grosor), AA)          # laterales
        cv2.line(img, P(cx + a, cy), P(cx + a, cy + h), color, G(grosor), AA)
        if relleno is None:   # detalles finos: parche y varillas de tensión
            cv2.ellipse(img, P(cx, cy), L(a - 6, b - 4), 0, 0, 360, color, G(0.8), AA)
            for k in (-0.6, 0.0, 0.6):
                y = cy + b * np.sqrt(1 - k * k)          # ecuación de la elipse: la varilla empieza justo en la curva del aro
                cv2.line(img, P(cx + k * a, y + 5), P(cx + k * a, y + h - 5), color, G(0.8), AA)

    # 5.2 PLATILLO Y CHARLES: elipse plana + soporte vertical hasta abajo
    else:
        cv2.line(img, P(cx, cy + b), (int(round(cx * e)), img.shape[0]), color, G(max(1, grosor / 2)), AA)   # soporte
        if ins['tipo'] == 'charles':   # el charles son dos platillos: dibujamos también el de abajo
            cv2.ellipse(img, P(cx, cy + 8), L(a, b), 0, 0, 180, color, G(grosor), AA)
        if relleno is not None:
            cv2.ellipse(img, P(cx, cy), L(a, b), 0, 0, 360, relleno, -1, AA)
        cv2.ellipse(img, P(cx, cy), L(a, b), 0, 0, 360, color, G(grosor), AA)
        if relleno is None:   # surco y campana del centro
            cv2.ellipse(img, P(cx, cy), L(a * 2 / 3, b * 2 / 3), 0, 0, 360, color, G(0.8), AA)
            cv2.ellipse(img, P(cx, cy - 2), L(a / 7, b / 3), 0, 0, 360, color, G(0.8), AA)


def dibujar_baqueta(frame, estela, x, y, vx, vy):
    """
    Estela de las últimas posiciones (una línea que se hace más gruesa hacia la punta), punta y flecha de velocidad.
    """
    e = frame.shape[1] / config.ANCHO
    def P(px, py):
        return int(round(px * e)), int(round(py * e))
    puntos = list(estela)
    for k in range(1, len(puntos)):                    # las más viejas (k pequeño), más finas y oscuras -> se desvanece
        f = k / len(puntos)
        cv2.line(frame, P(*puntos[k - 1]), P(*puntos[k]), (int(255 * f), int(200 * f), int(80 * f)),
                 max(1, int(round(4 * f * e))), AA)
    # Flecha solo si se mueve a más de 2 px/frame: comparamos con 4 = 2² para no calcular la raíz
    if vx * vx + vy * vy > 4:
        cv2.arrowedLine(frame, P(x, y), P(x + 3 * vx, y + 3 * vy), BLANCO, max(1, int(1.5 * e)), AA, tipLength=0.25)   # x3 para que se vea
    cv2.circle(frame, P(x, y), int(10 * e), BLANCO, max(1, int(2 * e)), AA)     # aro blanco
    cv2.circle(frame, P(x, y), int(5 * e), (80, 230, 0), -1, AA)                # punto verde (la bola)


# PRUEBA: python bateria.py
# Para probar este archivo solo (sin el desbloqueo): cámara + detección + Kalman + batería, con los FPS.
# Esperamos ver:
#   - al bajar rápido la baqueta sobre un instrumento: suena UNA vez y se ilumina en neón
#   - más fuerte cuanto más rápido golpeamos
#   - al apoyar la baqueta despacio o al subirla: no suena
#   - en la consola, cada golpe con su instrumento y su velocidad (sirve para contar golpes en los resultados)
# Teclas: q = salir
if __name__ == '__main__':
    from collections import deque
    from camara import Camara, abrir_ventana, mostrar
    from deteccion import Detector
    from kalman import TrackerKalman, actualizar_trackers

    cam = Camara()
    detector = Detector()
    trackers = [TrackerKalman(), TrackerKalman()]     # un Kalman por baqueta
    bateria = Bateria(n_baquetas=2)
    estelas = [deque(maxlen=12), deque(maxlen=12)]   # últimas posiciones de cada baqueta
    frames, fps, t0 = 0, 0, time.time()
    abrir_ventana('AirDrum')

    while True:
        frame = cam.leer()
        if frame is None:
            break
        bolas = detector.procesar(frame)          # detección
        actualizar_trackers(trackers, bolas)      # seguimiento

        bateria.dibujar(frame)                    # primero la batería, para que las baquetas queden POR ENCIMA
        for i, t in enumerate(trackers):
            if t.perdido() or t.frames_sin_ver > 3:
                estelas[i].clear()
                bateria.olvidar(i)
                continue
            x, y, vx, vy = t.estado()
            bateria.actualizar(i, x, y, vx, vy)
            estelas[i].append((x, y))
            dibujar_baqueta(frame, estelas[i], x, y, vx, vy)

        frames += 1
        if time.time() - t0 >= 1:
            fps, frames, t0 = frames / (time.time() - t0), 0, time.time()
        cv2.putText(frame, f'FPS: {fps:.0f}', (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, BLANCO, 2, AA)
        mostrar('AirDrum', frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    cam.cerrar()
    cv2.destroyAllWindows()
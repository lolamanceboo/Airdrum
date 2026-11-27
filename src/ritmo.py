"""
OBJETIVO

Minijuego de ritmo (tipo Guitar Hero) para AirDrum: suena una canción y hay que golpear cada tambor justo
cuando le toca.

    Aviso:  el tambor que toca se enciende en neón y un ANILLO de su color se va cerrando sobre él;
            cuando el anillo llega al tambor, es el momento de golpear
    Golpe:  lo detecta bateria.py igual que siempre (la bola atraviesa el parche hacia abajo)
    Nota:   PERFECTO (menos de 0,15 s de diferencia) = 100 puntos | BIEN (menos de 0,35 s) = 50 | FALLO = 0
    Combo:  golpes seguidos sin fallar. Al final, una nota de S a D según los puntos

Las canciones están en canciones.py (clásicos de dominio público). La música se sintetiza con NumPy con
sonido de consola antigua ("8 bits"): melodía con onda cuadrada, bajo con onda triangular, un bombo
y, más bajitos, los golpes que hay que tocar (para OÍR lo que viene).
    segundos por tiempo = 60 / bpm
"""

import os
import wave
import time
import cv2
import numpy as np
import pygame
import config
from canciones import CANCIONES

AA = cv2.LINE_AA
FUENTE = cv2.FONT_HERSHEY_DUPLEX
SR = 44100                         # muestras por segundo del sonido
NOMBRES = [ins['nombre'] for ins in config.INSTRUMENTOS]


# ---------- 1. SÍNTESIS DE SONIDO CON NUMPY ----------
SEMITONOS = {'C': -9, 'D': -7, 'E': -5, 'F': -4, 'G': -2, 'A': 0, 'B': 2}    # distancia a La dentro de la octava


def frecuencia(nota):
    """
    'A4' -> 440 Hz, 'F#5' -> 739.99 Hz. Cada semitono multiplica la frecuencia por 2^(1/12)
    (12 semitonos = una octava = el doble de frecuencia).
    """
    semitonos = SEMITONOS[nota[0]]
    if nota[1] == '#':
        semitonos += 1
    octava = int(nota[-1])
    return 440 * 2 ** ((semitonos + 12 * (octava - 4)) / 12)


def leer_partitura(compases):
    """
    Lista de compases ('B4:.5 C#5:.5 ...') -> lista de (inicio en tiempos, duración en tiempos, frecuencia o None).
    """
    notas, t = [], 0.0
    for compas in compases:
        for ficha in compas.split():
            nota, dur = ficha.split(':')
            notas.append((t, float(dur), None if nota == '-' else frecuencia(nota)))
            t += float(dur)
    return notas


def envolvente(t, dur):
    """
    Cómo cambia el volumen de una nota: sube en 5 ms (sin esto se oye un clic), se va apagando
    y baja a 0 en los últimos 20 ms.
    """
    return np.minimum(1, t / 0.005) * np.exp(-t / (0.6 * dur + 0.05)) * np.clip((dur - t) / 0.02, 0, 1)


def onda(tipo, f, dur, sr):
    """
    Una nota con forma de onda de consola antigua. fase = en qué punto del ciclo estamos (de 0 a 1).
        cuadrada: +1 el primer 25 % del ciclo y -1 el resto (pulso estrecho: el sonido "chiptune" de la melodía)
        triangular: sube y baja en línea recta (más suave: el bajo)
    """
    t = np.arange(int(dur * sr)) / sr
    fase = (t * f) % 1
    if tipo == 'cuadrada':
        s = np.where(fase < 0.25, 1.0, -1.0)
    else:
        s = 4 * np.abs(fase - 0.5) - 1
    return s * envolvente(t, dur)


def bombo(sr):
    """Bombo sintético: un seno cuya frecuencia baja de 150 a 45 Hz en 0,15 s (el 'pum')."""
    t = np.arange(int(0.25 * sr)) / sr
    f = 45 + 105 * np.exp(-t / 0.03)
    return np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t / 0.09)


def tono(f, dur, caida, armonicos=(1.0, 0.3), sr=SR):
    """Nota suave: suma de senos (fundamental + armónicos) que se apaga exponencialmente (la usa desbloqueo.py)."""
    t = np.arange(int(dur * sr)) / sr
    s = sum(a * np.sin(2 * np.pi * f * (k + 1) * t) for k, a in enumerate(armonicos))
    return s * np.exp(-t / caida)


def cargar_wav(nombre, sr):
    """Lee un .wav de la carpeta de sonidos (44100 Hz, mono) y lo pasa a la frecuencia sr si hace falta."""
    with wave.open(os.path.join(config.CARPETA_SONIDOS, nombre)) as w:
        datos = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32767
    if sr != 44100:
        datos = np.interp(np.arange(0, len(datos), 44100 / sr), np.arange(len(datos)), datos)
    return datos


def crear_musica(cancion, golpes):
    """
    Cuenta atrás (tic, tic, tic, tic) + la canción entera. Devuelve un pygame.mixer.Sound.
    golpes = lista de (tiempo desde el principio, instrumento) que hay que tocar.
    """
    sr, _, canales = pygame.mixer.get_init()                       # mismo formato que pygame (mono/estéreo, 44100/48000)
    spt = 60 / cancion['bpm']                                       # segundos por tiempo
    n_tiempos = 4 * len(cancion['melodia']) * cancion['repetir']
    inicio = config.TIEMPOS_CUENTA * spt
    audio = np.zeros(int((inicio + (n_tiempos + 2) * spt) * sr))

    def poner(sonido, segundo):                                     # suma un sonido a partir de un instante
        i = int(segundo * sr)
        trozo = sonido[:max(0, len(audio) - i)]
        audio[i:i + len(trozo)] += trozo

    for k in range(config.TIEMPOS_CUENTA):                          # cuenta atrás: tic agudo en cada tiempo
        poner(0.4 * tono(1500, 0.05, 0.015, sr=sr), k * spt)

    largo = 4 * len(cancion['melodia'])                             # tiempos de una vuelta
    for vuelta in range(cancion['repetir']):
        t0 = inicio + vuelta * largo * spt
        for t, dur, f in leer_partitura(cancion['melodia']):        # melodía: onda cuadrada
            if f:
                poner(0.22 * onda('cuadrada', f, 0.9 * dur * spt, sr), t0 + t * spt)
        for t, dur, f in leer_partitura(cancion['bajo']):           # bajo: onda triangular
            if f:
                poner(0.45 * onda('triangular', f, 0.9 * dur * spt, sr), t0 + t * spt)
        for t in range(0, largo, 2):                                # bombo en los tiempos 1 y 3 de cada compás
            poner(0.6 * bombo(sr), t0 + t * spt)

    sonidos = {ins['nombre']: cargar_wav(ins['sonido'], sr) for ins in config.INSTRUMENTOS}
    for t, nombre in golpes:                                        # golpes guía: lo que hay que tocar
        poner(config.VOLUMEN_GUIA * sonidos[nombre], inicio + t * spt)

    audio = 0.8 * audio / np.max(np.abs(audio))                     # normalizar a [-0.8, 0.8]
    muestras = np.repeat((audio * 32767).astype(np.int16), canales) # 16 bits; si es estéreo, la misma en los dos canales
    return pygame.mixer.Sound(buffer=muestras.tobytes())


# ---------- 2. EL JUEGO ----------
class Ritmo:
    def __init__(self):
        self.record = {}                 # mejor puntuación de cada canción
        self.musicas = {}                # música ya sintetizada de cada canción (se crea una vez, la primera vez que se toca)
        self.base = None
        self.activo = False
        self.terminado = False
        self.cancion = 0

    # 2.1 EMPEZAR UNA CANCIÓN
    def empezar(self, cancion=None):
        if cancion is not None:
            self.cancion = cancion
        datos = CANCIONES[self.cancion]
        self.parar()
        self.spt = 60 / datos['bpm']
        # Golpes que hay que tocar, en tiempos desde el principio: compás c de la vuelta v, tiempo t -> 4·(v·n + c) + t
        n = len(datos['golpes'])
        golpes = [(4 * (v * n + c) + t, ins) for v in range(datos['repetir'])
                  for c, compas in enumerate(datos['golpes']) for t, ins in compas]
        if self.cancion not in self.musicas:
            self.musicas[self.cancion] = crear_musica(datos, golpes)
        self.base = self.musicas[self.cancion]
        self.base.set_volume(config.VOLUMEN_BASE)
        self.base.play()
        self.inicio = time.time() + config.TIEMPOS_CUENTA * self.spt   # instante del primer tiempo de la canción
        self.notas = [{'t': self.inicio + t * self.spt, 'ins': NOMBRES.index(ins), 'estado': None} for t, ins in golpes]
        self.puntos, self.combo, self.combo_max = 0, 0, 0
        self.desfases = []               # diferencia (s) entre cada golpe acertado y su nota (para ajustar LATENCIA)
        self.efectos = []                # efectos visuales en curso: (tipo, instrumento, instante)
        self.t_combo = 0.0               # cuándo subió el combo por última vez (para que el número "salte")
        self.activo, self.terminado = True, False

    def parar(self):
        if self.base is not None:
            self.base.stop()
        self.activo = False

    # 2.2 CADA GOLPE QUE DETECTA bateria.py
    def golpe(self, k):
        """k = índice del instrumento golpeado."""
        if not self.activo or self.terminado:
            return
        # LATENCIA: el golpe lo vemos tarde (la imagen tarda en llegar del móvil y el tracker suaviza),
        # así que el instante REAL del golpe es un poco antes de ahora
        ahora = time.time() - config.LATENCIA
        # La nota pendiente de ese instrumento más cercana en el tiempo (si está dentro de la ventana)
        candidatas = [n for n in self.notas if n['estado'] is None and n['ins'] == k
                      and abs(n['t'] - ahora) <= config.VENTANA_BIEN]
        if not candidatas:                                  # golpe que no tocaba: se rompe el combo
            if ahora > self.inicio:
                self.combo = 0
                self.efectos.append(('sobra', k, time.time()))
            return
        nota = min(candidatas, key=lambda n: abs(n['t'] - ahora))
        self.desfases.append(ahora - nota['t'])            # > 0: tarde, < 0: pronto
        if abs(nota['t'] - ahora) <= config.VENTANA_PERFECTO:
            nota['estado'], self.puntos = 'perfecto', self.puntos + 100
        else:
            nota['estado'], self.puntos = 'bien', self.puntos + 50
        self.combo += 1
        self.combo_max = max(self.combo_max, self.combo)
        self.t_combo = time.time()
        self.efectos.append((nota['estado'], k, time.time()))

    # 2.3 ACTUALIZAR: notas que se han pasado sin golpear, encender tambores y fin de la canción
    def actualizar(self, bateria):
        if not self.activo or self.terminado:
            return
        ahora = time.time()
        for n in self.notas:
            # ya no da tiempo: fallo (con la misma corrección de LATENCIA que golpe())
            if n['estado'] is None and ahora - config.LATENCIA > n['t'] + config.VENTANA_BIEN:
                n['estado'] = 'fallo'
                self.combo = 0
                self.efectos.append(('fallo', n['ins'], ahora))
            if n['estado'] is None and n['t'] - config.ENCENDIDO_ANTES <= ahora:
                bateria.ultimo_golpe_instrumento[n['ins']] = ahora     # el tambor que toca se queda encendido
        if ahora > self.notas[-1]['t'] + 1.5:
            self.terminado = True
            nombre = CANCIONES[self.cancion]['nombre']
            self.record[nombre] = max(self.record.get(nombre, 0), self.puntos)

    # ---------- 3. DIBUJAR ----------
    def dibujar(self, frame):
        if not self.activo:
            return
        ahora = time.time()
        if self.terminado:
            self.dibujar_final(frame)
            return

        # 3.1 ANILLOS QUE SE CIERRAN: cada nota que viene tiene un anillo alrededor de su tambor que encoge
        #     del doble de tamaño al tamaño del tambor en ANTICIPACION segundos. Golpear cuando "encaja"
        for n in self.notas:
            falta = n['t'] - ahora
            if n['estado'] is None and 0 < falta <= config.ANTICIPACION:
                ins = config.INSTRUMENTOS[n['ins']]
                p = falta / config.ANTICIPACION                  # 1 = acaba de aparecer, 0 = ¡ya!
                escala = 1 + p
                ejes = (int((ins['ancho'] + 6) * escala), int((ins['alto'] + 8) * escala))
                cv2.ellipse(frame, ins['centro'], ejes, 0, 0, 360, ins['color'], 1 + int(3 * (1 - p)), AA)

        # 3.2 EFECTOS DE LOS GOLPES (duran 0,45 s): anillos que se expanden y la puntuación pequeña
        for tipo, k, t0 in self.efectos:
            p = (ahora - t0) / 0.45                              # de 0 a 1 mientras dura el efecto
            if p >= 1:
                continue
            ins = config.INSTRUMENTOS[k]
            cx, cy = ins['centro']
            a, b = ins['ancho'] + 6, ins['alto'] + 8
            if tipo in ('perfecto', 'bien'):
                color = (0, 215, 255) if tipo == 'perfecto' else ins['color']       # dorado o el color del tambor
                s = 1 + 0.8 * p
                cv2.ellipse(frame, (cx, cy), (int(a * s), int(b * s)), 0, 0, 360, color, max(1, int(4 * (1 - p))), AA)
                if tipo == 'perfecto':                           # destello: segundo anillo blanco y 8 rayos
                    cv2.ellipse(frame, (cx, cy), (int(a * (1 + 0.4 * p)), int(b * (1 + 0.4 * p))), 0, 0, 360,
                                (255, 255, 255), max(1, int(2 * (1 - p))), AA)
                    for ang in np.arange(8) * np.pi / 4:
                        r1, r2 = 1.2 + 0.6 * p, 1.5 + 0.9 * p
                        cv2.line(frame, (int(cx + a * r1 * np.cos(ang)), int(cy + b * 2 * r1 * np.sin(ang))),
                                 (int(cx + a * r2 * np.cos(ang)), int(cy + b * 2 * r2 * np.sin(ang))), color, 2, AA)
                texto = '+100' if tipo == 'perfecto' else '+50'
                texto_centrado(frame, texto, cx, int(cy - b - 12 - 25 * p), 0.6, color, 1)
            else:                                                # fallo (rojo) o golpe que sobraba (gris): una x
                color = (60, 60, 255) if tipo == 'fallo' else (160, 160, 160)
                d = 10
                cv2.line(frame, (cx - d, cy - d), (cx + d, cy + d), color, 3, AA)
                cv2.line(frame, (cx - d, cy + d), (cx + d, cy - d), color, 3, AA)
        self.efectos = [e for e in self.efectos if ahora - e[2] < 0.45]

        # 3.3 MARCADOR: franja oscura arriba con la canción, los puntos y el combo, y la barra de progreso
        datos = CANCIONES[self.cancion]
        franja = frame[45:95]
        franja[:] = (franja * 0.4).astype(np.uint8)              # oscurecer solo esa franja (semitransparente)
        cv2.putText(frame, datos['nombre'], (15, 66), FUENTE, 0.5, (255, 255, 255), 1, AA)
        cv2.putText(frame, datos['autor'], (15, 86), FUENTE, 0.4, (170, 170, 170), 1, AA)
        texto_centrado(frame, f'{self.puntos}', 320, 82, 1.0, (255, 255, 255), 2)
        if self.combo >= 2:                                      # combo: más grande justo al subir, y cambia de color
            salto = max(0.0, 1 - (ahora - self.t_combo) / 0.15)
            color = (255, 255, 255) if self.combo < 5 else (0, 230, 255) if self.combo < 10 else (0, 140, 255)
            cv2.putText(frame, f'x{self.combo}', (520, 84), FUENTE, 0.8 + 0.3 * salto, color, 2, AA)
            cv2.putText(frame, 'COMBO', (520, 60), FUENTE, 0.35, (170, 170, 170), 1, AA)
        progreso = np.clip((ahora - self.inicio) / (self.notas[-1]['t'] - self.inicio), 0, 1)
        cv2.rectangle(frame, (0, 95), (int(640 * progreso), 98), (255, 200, 0), -1)

        # 3.4 CUENTA ATRÁS: número grande con un círculo que se cierra en cada tiempo
        if ahora < self.inicio:
            quedan = (self.inicio - ahora) / self.spt            # tiempos que faltan
            numero = int(np.ceil(quedan))
            p = numero - quedan                                  # de 0 a 1 dentro de cada tiempo
            cv2.circle(frame, (320, 215), int(70 - 30 * p), (255, 200, 0), 3, AA)
            texto_centrado(frame, str(numero), 320, 240, 2.2, (255, 255, 255), 4)

    def dibujar_final(self, frame):
        """Pantalla final: nota de S a D, puntos y estadísticas."""
        nombre = CANCIONES[self.cancion]['nombre']
        estados = [n['estado'] for n in self.notas]
        perfectos, bien = estados.count('perfecto'), estados.count('bien')
        fallos = len(estados) - perfectos - bien
        porcentaje = self.puntos / (100 * len(estados))          # puntos sobre el máximo posible
        nota, color = next((n, c) for lim, n, c in [(0.95, 'S', (0, 215, 255)), (0.85, 'A', (0, 255, 120)),
                                                    (0.70, 'B', (255, 200, 0)), (0.50, 'C', (255, 120, 200)),
                                                    (0.00, 'D', (80, 80, 255))] if porcentaje >= lim)
        frame[:] = (frame * 0.3).astype(np.uint8)
        cv2.rectangle(frame, (130, 105), (510, 415), (40, 30, 20), -1)
        cv2.rectangle(frame, (130, 105), (510, 415), (255, 200, 0), 2, AA)
        texto_centrado(frame, nombre.upper(), 320, 135, 0.6, (255, 255, 255), 1, False)
        texto_centrado(frame, nota, 320, 225, 3.0, color, 6, False)
        texto_centrado(frame, f'{self.puntos} puntos', 320, 270, 0.9, (255, 255, 255), 2, False)
        texto_centrado(frame, f'Perfectos {perfectos}   Bien {bien}   Fallos {fallos}', 320, 305, 0.5, (220, 220, 220), 1, False)
        texto_centrado(frame, f'Combo maximo {self.combo_max}   Record {self.record.get(nombre, 0)}', 320, 330, 0.5, (220, 220, 220), 1, False)
        if self.desfases:                                        # para ajustar LATENCIA en config.py
            media = 1000 * np.mean(self.desfases)
            texto_centrado(frame, f'Desfase medio: {abs(media):.0f} ms {"tarde" if media > 0 else "pronto"}',
                           320, 355, 0.45, (180, 220, 255), 1, False)
        texto_centrado(frame, 'R repetir   1 2 3 cancion   M tocar libre', 320, 395, 0.45, (170, 170, 170), 1, False)


def texto_centrado(frame, texto, cx, y, escala, color, grosor, sombra=True):
    """Texto centrado en x = cx. Con sombra negra desplazada para que se lea sobre la imagen de la cámara
    (sobre el panel oscuro del final no hace falta)."""
    (w, _), _ = cv2.getTextSize(texto, FUENTE, escala, grosor)
    x = cx - w // 2
    if sombra:
        cv2.putText(frame, texto, (x + 2, y + 2), FUENTE, escala, (0, 0, 0), grosor + 1, AA)
    cv2.putText(frame, texto, (x, y), FUENTE, escala, color, grosor, AA)

"""
OBJETIVO

Minijuego de ritmo (tipo Guitar Hero) para AirDrum: suena una música de fondo y los tambores se van
encendiendo al ritmo de la canción. Hay que golpear cada tambor justo cuando le toca.

    Aviso:  un anillo del color del tambor se va cerrando sobre él; cuando llega al borde, toca golpear
    Golpe:  lo detecta bateria.py igual que siempre (la bola atraviesa el parche hacia abajo)
    Nota:   PERFECTO (menos de 0,10 s de diferencia) = 100 puntos | BIEN (menos de 0,25 s) = 50 | FALLO = 0
    Combo:  golpes seguidos sin fallar

La canción es una lista de golpes (tiempo, instrumento) en config.CANCIONES. Para pasar de "tiempos" a segundos:
    segundos por tiempo = 60 / bpm
"""

import time
import cv2
import numpy as np
import pygame
import config

AA = cv2.LINE_AA
SR = 44100                         # muestras por segundo del sonido (igual que pygame.mixer)
NOMBRES = [ins['nombre'] for ins in config.INSTRUMENTOS]


# ---------- Música de fondo (composición propia, generada con NumPy) ----------
# Acordes La menor - Fa - Do - Sol, uno por compás: bajo en cada tiempo y un arpegio en corcheas.
ACORDES = [(110.00, [220.00, 261.63, 329.63]),     # La menor: bajo La, notas La-Do-Mi
           (87.31, [174.61, 220.00, 261.63]),      # Fa:       bajo Fa, notas Fa-La-Do
           (130.81, [261.63, 329.63, 392.00]),     # Do:       bajo Do, notas Do-Mi-Sol
           (98.00, [196.00, 246.94, 293.66])]      # Sol:      bajo Sol, notas Sol-Si-Re


def tono(f, dur, caida, armonicos=(1.0, 0.3), sr=SR):
    """Una nota: suma de senos (fundamental + armónicos) que se apaga exponencialmente."""
    t = np.arange(int(dur * sr)) / sr
    onda = sum(a * np.sin(2 * np.pi * f * (k + 1) * t) for k, a in enumerate(armonicos))
    return onda * np.exp(-t / caida)


def crear_base(bpm, n_compases):
    """Cuenta atrás (tic, tic, tic, tic) + n_compases de música. Devuelve un pygame.mixer.Sound."""
    # Generamos el sonido con el mismo formato que está usando pygame (en algunos ordenadores es estéreo o 48000 Hz)
    sr, _, canales = pygame.mixer.get_init()
    spt = 60 / bpm                                                  # segundos por tiempo
    total = int((config.TIEMPOS_CUENTA + 4 * n_compases + 2) * spt * sr)
    audio = np.zeros(total)

    def poner(sonido, segundo):
        i = int(segundo * sr)
        trozo = sonido[:max(0, total - i)]
        audio[i:i + len(trozo)] += trozo

    for k in range(config.TIEMPOS_CUENTA):                          # cuenta atrás: tic agudo en cada tiempo
        poner(0.5 * tono(1500, 0.05, 0.015, sr=sr), k * spt)
    inicio = config.TIEMPOS_CUENTA * spt
    for c in range(n_compases):
        bajo, notas = ACORDES[c % 4]
        for tiempo in range(4):
            t0 = inicio + (4 * c + tiempo) * spt
            poner(0.6 * tono(bajo, spt, 0.35, (1.0, 0.5, 0.2), sr), t0)                    # bajo
            for media in range(2):                                                     # arpegio en corcheas
                nota = notas[(2 * tiempo + media) % 3] * 2
                poner(0.25 * tono(nota, spt / 2, 0.12, (1.0, 0.2), sr), t0 + media * spt / 2)
    audio = audio / np.max(np.abs(audio)) * 0.8
    muestras = np.repeat((audio * 32767).astype(np.int16), canales)    # si es estéreo, la misma muestra en los dos canales
    return pygame.mixer.Sound(buffer=muestras.tobytes())


class Ritmo:
    def __init__(self):
        self.record = {}                 # mejor puntuación de cada canción
        self.base = None
        self.activo = False

    # 1. EMPEZAR UNA CANCIÓN
    def empezar(self, cancion=None):
        if cancion is not None:
            self.cancion = cancion
        elif not hasattr(self, 'cancion'):
            self.cancion = 0
        datos = config.CANCIONES[self.cancion]
        self.parar()
        self.spt = 60 / datos['bpm']                                    # segundos por tiempo
        self.base = crear_base(datos['bpm'], datos['vueltas'] + 1)
        self.base.set_volume(config.VOLUMEN_BASE)
        self.base.play()
        self.inicio = time.time() + config.TIEMPOS_CUENTA * self.spt   # instante del primer tiempo de la canción

        # Lista de notas: cada golpe del patrón en cada vuelta, y el final (en segundos desde el inicio)
        golpes = [(4 * v + t, ins) for v in range(datos['vueltas']) for t, ins in datos['patron']]
        golpes += [(4 * datos['vueltas'] + t, ins) for t, ins in datos['final']]
        self.notas = [{'t': self.inicio + t * self.spt, 'ins': NOMBRES.index(ins), 'estado': None}
                      for t, ins in golpes]
        self.puntos, self.combo, self.combo_max = 0, 0, 0
        self.textos = []                 # mensajes que flotan: (texto, color, x, y, instante)
        self.activo = True
        self.terminado = False

    def parar(self):
        if self.base is not None:
            self.base.stop()
        self.activo = False

    def mensaje(self, texto, color, k):
        cx, cy = config.INSTRUMENTOS[k]['centro']
        self.textos.append((texto, color, cx, cy - 45, time.time()))

    # 2. CADA GOLPE QUE DETECTA bateria.py
    def golpe(self, k):
        """k = índice del instrumento golpeado."""
        if not self.activo or self.terminado:
            return
        ahora = time.time()
        # La nota pendiente de ese instrumento más cercana en el tiempo (si está dentro de la ventana)
        candidatas = [n for n in self.notas if n['estado'] is None and n['ins'] == k
                      and abs(n['t'] - ahora) <= config.VENTANA_BIEN]
        if not candidatas:                                  # golpe que no tocaba: se rompe el combo
            if ahora > self.inicio:
                self.combo = 0
                self.mensaje('X', (150, 150, 150), k)
            return
        nota = min(candidatas, key=lambda n: abs(n['t'] - ahora))
        if abs(nota['t'] - ahora) <= config.VENTANA_PERFECTO:
            nota['estado'], puntos, color = 'perfecto', 100, (0, 255, 255)
        else:
            nota['estado'], puntos, color = 'bien', 50, (0, 255, 0)
        self.puntos += puntos
        self.combo += 1
        self.combo_max = max(self.combo_max, self.combo)
        self.mensaje(nota['estado'].upper(), color, k)

    # 3. ACTUALIZAR: notas que se han pasado sin golpear, encender tambores y fin de la canción
    def actualizar(self, bateria):
        if not self.activo or self.terminado:
            return
        ahora = time.time()
        for n in self.notas:
            if n['estado'] is None and ahora > n['t'] + config.VENTANA_BIEN:   # ya no da tiempo: fallo
                n['estado'] = 'fallo'
                self.combo = 0
                self.mensaje('FALLO', (60, 60, 255), n['ins'])
            if n['estado'] is None and abs(n['t'] - ahora) < 0.08:
                bateria.ultimo_golpe_instrumento[n['ins']] = ahora             # el tambor se enciende en su momento
        if ahora > self.notas[-1]['t'] + 1.5:
            self.terminado = True
            nombre = config.CANCIONES[self.cancion]['nombre']
            self.record[nombre] = max(self.record.get(nombre, 0), self.puntos)

    # 4. DIBUJAR
    def dibujar(self, frame):
        if not self.activo:
            return
        ahora = time.time()
        datos = config.CANCIONES[self.cancion]
        nombre = datos['nombre']

        # Anillos que se cierran sobre el tambor: llegan a su borde justo cuando hay que golpear
        for n in self.notas:
            falta = n['t'] - ahora
            if n['estado'] is None and 0 < falta <= config.ANTICIPACION:
                ins = config.INSTRUMENTOS[n['ins']]
                escala = 1 + 1.2 * falta / config.ANTICIPACION
                grosor = 2 + int(3 * (1 - falta / config.ANTICIPACION))
                ejes = (int(ins['ancho'] * escala), int((ins['alto'] + 12) * escala))
                cv2.ellipse(frame, ins['centro'], ejes, 0, 0, 360, ins['color'], grosor, AA)

        # Mensajes PERFECTO / BIEN / FALLO que suben y desaparecen
        for texto, color, x, y, t in self.textos:
            p = (ahora - t) / 0.7
            if p < 1:
                texto_centrado(frame, texto, x, int(y - 30 * p), 0.7, color, 2)
        self.textos = [m for m in self.textos if ahora - m[4] < 0.7]

        # Marcador arriba y barra de progreso
        texto_centrado(frame, nombre.upper(), 320, 62, 0.6, (255, 255, 255), 1)
        texto_centrado(frame, f'PUNTOS: {self.puntos}    COMBO: {self.combo}    RECORD: {self.record.get(nombre, 0)}',
                       320, 88, 0.6, (0, 255, 255), 2)
        progreso = np.clip((ahora - self.inicio) / (self.notas[-1]['t'] - self.inicio), 0, 1)
        cv2.rectangle(frame, (170, 98), (470, 104), (80, 80, 80), -1)
        cv2.rectangle(frame, (170, 98), (170 + int(300 * progreso), 104), (0, 255, 255), -1)

        # Cuenta atrás: 1, 2, 3, 4 en grande
        if ahora < self.inicio:
            tiempo = config.TIEMPOS_CUENTA - int((self.inicio - ahora) / self.spt)
            texto_centrado(frame, str(max(1, tiempo)), 320, 230, 3.0, (255, 255, 255), 5)

        # Pantalla final
        if self.terminado:
            aciertos = [n['estado'] for n in self.notas]
            perfectos, bien = aciertos.count('perfecto'), aciertos.count('bien')
            porcentaje = 100 * (perfectos + bien) / len(aciertos)
            frame[:] = (frame * 0.35).astype(np.uint8)
            texto_centrado(frame, 'CANCION TERMINADA', 320, 150, 1.2, (0, 255, 255), 3)
            texto_centrado(frame, f'{self.puntos} PUNTOS', 320, 215, 1.4, (255, 255, 255), 3)
            texto_centrado(frame, f'Aciertos: {porcentaje:.0f} %   (perfectos {perfectos}, bien {bien}, fallos {len(aciertos) - perfectos - bien})',
                           320, 260, 0.55, (220, 220, 220), 1)
            texto_centrado(frame, f'Combo maximo: {self.combo_max}    Record: {self.record.get(nombre, 0)}', 320, 290, 0.6, (220, 220, 220), 1)
            texto_centrado(frame, 'R = repetir   1, 2, 3 = otra cancion   M = tocar libre', 320, 350, 0.55, (200, 200, 200), 1)


def texto_centrado(frame, texto, cx, y, escala, color, grosor):
    (w, _), _ = cv2.getTextSize(texto, cv2.FONT_HERSHEY_DUPLEX, escala, grosor)
    x = cx - w // 2
    for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2)]:           # sombra negra alrededor para que se lea
        cv2.putText(frame, texto, (x + dx, y + dy), cv2.FONT_HERSHEY_DUPLEX, escala, (0, 0, 0), grosor, AA)
    cv2.putText(frame, texto, (x, y), cv2.FONT_HERSHEY_DUPLEX, escala, color, grosor, AA)

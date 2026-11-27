"""
OBJETIVO

Minijuego de ritmo (tipo Guitar Hero) para AirDrum: suena una música de fondo y los tambores se van
encendiendo al ritmo de la canción. Hay que golpear cada tambor justo cuando le toca.

    Aviso:  el tambor que toca se enciende en neón de su color un poco antes de su momento (ENCENDIDO_ANTES)
            y sigue encendido hasta que lo golpeas o se pasa el tiempo
    Golpe:  lo detecta bateria.py igual que siempre (la bola atraviesa el parche hacia abajo)
    Nota:   PERFECTO (menos de 0,10 s de diferencia) = 100 puntos | BIEN (menos de 0,25 s) = 50 | FALLO = 0
    Combo:  golpes seguidos sin fallar

La canción es una lista de compases, y cada compás una lista de golpes (tiempo, instrumento), en config.CANCIONES.
De fondo suena esa misma canción (los golpes guía, más bajitos) con un bajo que marca los tiempos.
Para pasar de "tiempos" a segundos:
    segundos por tiempo = 60 / bpm
"""

import os
import wave
import time
import cv2
import numpy as np
import pygame
import config

AA = cv2.LINE_AA
SR = 44100                         # muestras por segundo del sonido (igual que pygame.mixer)
NOMBRES = [ins['nombre'] for ins in config.INSTRUMENTOS]


# ---------- Música de fondo (generada con NumPy) ----------
# Es la propia canción que hay que tocar: los golpes de la batería suenan bajitos justo cuando se enciende cada
# tambor (así se OYE lo que hay que tocar), y por debajo un bajo que marca cada tiempo para llevar el ritmo.
# Acordes La menor - Fa - Do - Sol, uno por compás.
BAJOS = [110.00, 87.31, 130.81, 98.00]       # La, Fa, Do, Sol (Hz)


def tono(f, dur, caida, armonicos=(1.0, 0.3), sr=SR):
    """Una nota: suma de senos (fundamental + armónicos) que se apaga exponencialmente."""
    t = np.arange(int(dur * sr)) / sr
    onda = sum(a * np.sin(2 * np.pi * f * (k + 1) * t) for k, a in enumerate(armonicos))
    return onda * np.exp(-t / caida)


def cargar_wav(nombre, sr):
    """Lee un .wav de la carpeta de sonidos (44100 Hz, mono) y lo pasa a la frecuencia sr si hace falta."""
    with wave.open(os.path.join(config.CARPETA_SONIDOS, nombre)) as w:
        datos = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32767
    if sr != 44100:
        datos = np.interp(np.arange(0, len(datos), 44100 / sr), np.arange(len(datos)), datos)
    return datos


def crear_base(bpm, n_compases, golpes):
    """Cuenta atrás (tic, tic, tic, tic) + la canción: golpes guía de la batería y bajo. Devuelve un pygame.mixer.Sound.
    golpes = lista de (tiempo desde el principio de la canción, nombre del instrumento)."""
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
    for c in range(n_compases):                                     # bajo: una nota en cada tiempo
        for tiempo in range(4):
            poner(0.35 * tono(BAJOS[c % 4], spt, 0.25, (1.0, 0.5, 0.2), sr), inicio + (4 * c + tiempo) * spt)
    sonidos = {ins['nombre']: cargar_wav(ins['sonido'], sr) for ins in config.INSTRUMENTOS}
    for tiempo, nombre in golpes:                                   # golpes guía: lo que hay que tocar
        poner(config.VOLUMEN_GUIA * sonidos[nombre], inicio + tiempo * spt)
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
        # Lista de golpes: cada golpe de cada compás, pasado a tiempos desde el principio (compás c, tiempo t -> 4c + t)
        golpes = [(4 * c + t, ins) for c, compas in enumerate(datos['compases']) for t, ins in compas]
        self.base = crear_base(datos['bpm'], len(datos['compases']), golpes)
        self.base.set_volume(config.VOLUMEN_BASE)
        self.base.play()
        self.inicio = time.time() + config.TIEMPOS_CUENTA * self.spt   # instante del primer tiempo de la canción
        self.notas = [{'t': self.inicio + t * self.spt, 'ins': NOMBRES.index(ins), 'estado': None}
                      for t, ins in golpes]
        self.puntos, self.combo, self.combo_max = 0, 0, 0
        self.desfases = []               # diferencia (s) entre cada golpe acertado y su nota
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
        # LATENCIA: el golpe lo vemos tarde (la imagen tarda en llegar del móvil y el tracker suaviza), así que el
        # instante REAL del golpe es un poco antes de ahora. Sin esto, todos los golpes salen tarde (BIEN o FALLO)
        ahora = time.time() - config.LATENCIA
        # La nota pendiente de ese instrumento más cercana en el tiempo (si está dentro de la ventana)
        candidatas = [n for n in self.notas if n['estado'] is None and n['ins'] == k
                      and abs(n['t'] - ahora) <= config.VENTANA_BIEN]
        if not candidatas:                                  # golpe que no tocaba: se rompe el combo
            if ahora > self.inicio:
                self.combo = 0
                self.mensaje('X', (150, 150, 150), k)
            return
        nota = min(candidatas, key=lambda n: abs(n['t'] - ahora))
        self.desfases.append(ahora - nota['t'])            # > 0: golpe tarde, < 0: golpe pronto (para ajustar LATENCIA)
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
            # ya no da tiempo: fallo (con la misma corrección de LATENCIA que golpe(), para no dar por fallada
            # una nota cuyo golpe todavía no nos ha llegado)
            if n['estado'] is None and ahora - config.LATENCIA > n['t'] + config.VENTANA_BIEN:
                n['estado'] = 'fallo'
                self.combo = 0
                self.mensaje('FALLO', (60, 60, 255), n['ins'])
            if n['estado'] is None and n['t'] - config.ENCENDIDO_ANTES <= ahora:
                bateria.ultimo_golpe_instrumento[n['ins']] = ahora             # el tambor que toca se queda encendido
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
            # Desfase medio: si sale siempre positivo (tarde) o negativo (pronto), sumarlo a LATENCIA en config.py
            if self.desfases:
                media = 1000 * np.mean(self.desfases)
                lado = 'tarde' if media > 0 else 'pronto'
                texto_centrado(frame, f'Desfase medio: {abs(media):.0f} ms {lado}', 320, 318, 0.55, (180, 220, 255), 1)
            texto_centrado(frame, 'R = repetir   1, 2, 3 = otra cancion   M = tocar libre', 320, 350, 0.55, (200, 200, 200), 1)


def texto_centrado(frame, texto, cx, y, escala, color, grosor):
    (w, _), _ = cv2.getTextSize(texto, cv2.FONT_HERSHEY_DUPLEX, escala, grosor)
    x = cx - w // 2
    for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2)]:           # sombra negra alrededor para que se lea
        cv2.putText(frame, texto, (x + dx, y + dy), cv2.FONT_HERSHEY_DUPLEX, escala, (0, 0, 0), grosor, AA)
    cv2.putText(frame, texto, (x, y), cv2.FONT_HERSHEY_DUPLEX, escala, color, grosor, AA)

"""
OBJETIVO

Piezas de dibujo comunes para que toda la interfaz tenga el mismo estilo (barra superior, paneles, etiquetas...).

La imagen se PROCESA a 640x480 (la resolución de la calibración), pero se DIBUJA sobre una copia agrandada
(main.py la hace con config.ESCALA_VISTA = 2, es decir, 1280x960). Así, a pantalla completa, las líneas y el texto
salen nítidos en vez de pixelados por agrandar una imagen pequeña.

Todas las funciones reciben coordenadas del sistema de 640x480 y las multiplican por la escala de la imagen en la
que dibujan (escala = ancho de la imagen / 640). Con una imagen de 640x480 (las pruebas de cada módulo), escala = 1.
"""

import cv2
import numpy as np
import config

FUENTE = cv2.FONT_HERSHEY_DUPLEX
AA = cv2.LINE_AA

# Paleta (BGR)
ACENTO = (255, 190, 40)        # azul claro
VERDE = (110, 215, 70)
NARANJA = (40, 160, 255)
ROJO = (80, 80, 240)
BLANCO = (255, 255, 255)
GRIS = (175, 175, 175)


def escala(img):
    return img.shape[1] / config.ANCHO


def p(img, x, y):
    """Punto (x, y) en coordenadas de 640x480 -> píxeles de img."""
    e = escala(img)
    return int(round(x * e)), int(round(y * e))


def grosor(img, g):
    """Grosor de línea escalado (como mínimo 1 píxel)."""
    return max(1, int(round(g * escala(img))))


def oscurecer(img, x0, y0, x1, y1, alfa=0.6, radio=0):
    """
    Panel semitransparente: oscurece el rectángulo (se sigue viendo la imagen detrás).
    Con radio > 0, solo dentro de un rectángulo de esquinas redondeadas (usamos una máscara).
    """
    (a, b), (c, d) = p(img, x0, y0), p(img, x1, y1)
    a, b, c, d = max(a, 0), max(b, 0), min(c, img.shape[1]), min(d, img.shape[0])
    zona = img[b:d, a:c]
    oscura = cv2.convertScaleAbs(zona, alpha=1 - alfa)       # zona · (1 - alfa) (más rápido que con NumPy)
    if radio <= 0:
        zona[:] = oscura
        return
    mascara = np.zeros(zona.shape[:2], np.uint8)
    _redondeado(mascara, 0, 0, c - a - 1, d - b - 1, 255, int(radio * escala(img)), -1)
    cv2.copyTo(oscura, mascara, zona)                         # copia solo donde la máscara es blanca


def _redondeado(img, a, b, c, d, color, r, t):
    """Rectángulo redondeado en PÍXELES. Relleno (t = -1): dos rectángulos en cruz + un círculo en cada esquina.
    Borde: 4 líneas + 4 arcos de 90º."""
    if t < 0:
        cv2.rectangle(img, (a + r, b), (c - r, d), color, -1)
        cv2.rectangle(img, (a, b + r), (c, d - r), color, -1)
        for cx, cy in ((a + r, b + r), (c - r, b + r), (a + r, d - r), (c - r, d - r)):
            cv2.circle(img, (cx, cy), r, color, -1, AA)
    else:
        cv2.line(img, (a + r, b), (c - r, b), color, t, AA)
        cv2.line(img, (a + r, d), (c - r, d), color, t, AA)
        cv2.line(img, (a, b + r), (a, d - r), color, t, AA)
        cv2.line(img, (c, b + r), (c, d - r), color, t, AA)
        for (cx, cy), ang in (((a + r, b + r), 180), ((c - r, b + r), 270), ((c - r, d - r), 0), ((a + r, d - r), 90)):
            cv2.ellipse(img, (cx, cy), (r, r), ang, 0, 90, color, t, AA)


def rect_redondeado(img, x0, y0, x1, y1, color, radio=6, g=-1):
    """Rectángulo con las esquinas redondeadas (OpenCV no lo tiene). g = -1: relleno; si no, grosor del borde."""
    (a, b), (c, d) = p(img, x0, y0), p(img, x1, y1)
    _redondeado(img, a, b, c, d, color, int(radio * escala(img)), -1 if g < 0 else grosor(img, g))


def ancho_texto(img, texto, tam, g=1):
    """Ancho del texto en coordenadas de 640x480."""
    (w, _), _ = cv2.getTextSize(texto, FUENTE, tam * escala(img), grosor(img, g))
    return w / escala(img)


def texto(img, txt, x, y, tam, color=BLANCO, g=1, centrado=False, derecha=False, sombra=False):
    """
    Escribe txt con la línea base en y. centrado: x es el centro; derecha: x es el final.
    sombra: una copia negra desplazada debajo, para que se lea sobre la imagen de la cámara.
    Ojo: las fuentes de OpenCV solo tienen ASCII (sin tildes ni ñ).
    """
    w = ancho_texto(img, txt, tam, g)
    if centrado:
        x -= w / 2
    elif derecha:
        x -= w
    if sombra:
        cv2.putText(img, txt, p(img, x + 1.5, y + 1.5), FUENTE, tam * escala(img), (0, 0, 0), grosor(img, g) + 1, AA)
    cv2.putText(img, txt, p(img, x, y), FUENTE, tam * escala(img), color, grosor(img, g), AA)
    return w


def etiqueta(img, txt, x, y, color, tam=0.4, derecha=False, icono=None):
    """
    Etiqueta tipo "pastilla": fondo oscuro de su color, borde y texto de su color. (x, y) = esquina superior
    izquierda (o derecha si derecha=True). icono = 'cerrado'/'abierto' para dibujar un candado delante.
    Devuelve el ancho de la etiqueta.
    """
    w = ancho_texto(img, txt, tam) + 16 + (12 if icono else 0)
    h = 18
    if derecha:
        x -= w
    rect_redondeado(img, x, y, x + w, y + h, tuple(int(c * 0.25) for c in color), radio=9)
    rect_redondeado(img, x, y, x + w, y + h, color, radio=9, g=1)
    xt = x + 8
    if icono:
        candado(img, x + 12, y + h / 2, icono == 'abierto', color)
        xt += 12
    texto(img, txt, xt, y + h / 2 + 5 * tam / 0.4, tam, color)
    return w


def candado(img, cx, cy, abierto, color):
    """Icono de candado centrado en (cx, cy): cuerpo relleno + arco (abierto = arco desplazado hacia arriba)."""
    cv2.rectangle(img, p(img, cx - 4, cy - 1), p(img, cx + 4, cy + 5), color, -1)
    sube = 3 if abierto else 0
    cv2.ellipse(img, p(img, cx, cy - 2 - sube), (int(3 * escala(img)), int(4 * escala(img))), 0, 180, 360,
                color, grosor(img, 1.3), AA)
    if abierto:
        cv2.line(img, p(img, cx + 3, cy - 5), p(img, cx + 3, cy - 2), color, grosor(img, 1.3), AA)


def barra_superior(img, fps, tracker, abierto, modo_ritmo=False):
    """Barra de arriba: logo, tracker activo, FPS y estado (bloqueado / desbloqueado / modo ritmo)."""
    oscurecer(img, 0, 0, config.ANCHO, 30, 0.65)
    cv2.circle(img, p(img, 18, 15), int(6 * escala(img)), ACENTO, -1, AA)            # logo: punto + nombre
    cv2.circle(img, p(img, 18, 15), int(2.5 * escala(img)), (40, 30, 20), -1, AA)
    texto(img, 'AirDrum', 30, 21, 0.55)
    # Tracker en el centro: Kalman (el obligatorio) en azul y partículas (el extra) en magenta
    nombre = 'KALMAN' if tracker == 'kalman' else 'PARTICULAS'
    color = ACENTO if tracker == 'kalman' else (230, 90, 230)
    w = ancho_texto(img, nombre, 0.4) + 16
    etiqueta(img, nombre, config.ANCHO / 2 - w / 2, 6, color)
    # Estado a la derecha y los FPS a su izquierda
    if modo_ritmo:
        w = etiqueta(img, 'MODO RITMO', config.ANCHO - 10, 6, (230, 90, 230), derecha=True)
    elif abierto:
        w = etiqueta(img, 'DESBLOQUEADO', config.ANCHO - 10, 6, VERDE, derecha=True, icono='abierto')
    else:
        w = etiqueta(img, 'BLOQUEADO', config.ANCHO - 10, 6, NARANJA, derecha=True, icono='cerrado')
    texto(img, f'{fps:.0f} FPS', config.ANCHO - 22 - w, 20, 0.42, GRIS, derecha=True)


def aviso(img, txt, color=NARANJA):
    """Mensaje centrado en la pantalla, sobre un panel oscuro."""
    w = ancho_texto(img, txt, 0.6) + 40
    x0, x1 = config.ANCHO / 2 - w / 2, config.ANCHO / 2 + w / 2
    oscurecer(img, x0, 215, x1, 255, 0.75, radio=8)
    rect_redondeado(img, x0, 215, x1, 255, color, radio=8, g=1.5)
    texto(img, txt, config.ANCHO / 2, 242, 0.6, color, centrado=True)

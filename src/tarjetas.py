"""
OBJETIVO

Dibujar las tarjetas del desbloqueo: trozos de partitura de batería. Cada tarjeta tiene

    un pentagrama (5 líneas negras sobre fondo blanco) + UNA nota cuya altura dice el instrumento
    + el logo de AirDrum y unas bandas con figuras (la "textura" que necesita SIFT para reconocer la tarjeta)

Este archivo se usa de dos formas:
    - python tarjetas.py -> crea tarjetas/tarjetas.pdf (una tarjeta por hoja A4) para imprimirlas
    - desbloqueo.py llama a dibujar_tarjeta(None) para tener la PLANTILLA (la tarjeta sin nota) con la que
      compara SIFT. Así la plantilla y las tarjetas impresas salen del mismo código y no se pueden desincronizar.

Todas las medidas están en la tarjeta "canónica" de 840x594 px (proporción de un A4 apaisado). Es el mismo
sistema de coordenadas en el que desbloqueo.py endereza la tarjeta con la homografía.
"""

import os
import cv2
import numpy as np
import config

NEGRO, BLANCO = 0, 255
AA = cv2.LINE_AA


def y_posicion(p):
    """
    Altura (y) de la posición p del pentagrama. p cuenta en medios espacios desde la línea de abajo:
        p = 0, 2, 4, 6, 8 -> las 5 líneas      p = 1, 3, 5, 7 -> los 4 espacios      p = 9, 10 -> por encima
    """
    return config.PENTAGRAMA_Y_ABAJO - p * config.SEPARACION_LINEAS / 2


def dibujar_tarjeta(instrumento=None, escala=1):
    """
    Devuelve la tarjeta en gris (uint8). instrumento = nombre de config.INSTRUMENTOS, o None para la plantilla
    sin nota. escala = 1 para la tarjeta canónica (840x594); 3 para imprimir con buena resolución.
    """
    W, H = config.TARJETA_ANCHO, config.TARJETA_ALTO
    img = np.full((H * escala, W * escala), BLANCO, np.uint8)

    def p(x, y):   # de coordenadas canónicas a píxeles de esta imagen
        return int(round(x * escala)), int(round(y * escala))

    # 1. MARCO
    cv2.rectangle(img, p(12, 12), p(W - 12, H - 12), NEGRO, 3 * escala, AA)

    # 2. LOGO (arriba a la izquierda): letras gruesas y dos baquetas cruzadas -> muchas esquinas para SIFT
    cv2.putText(img, 'AirDrum', p(40, 120), cv2.FONT_HERSHEY_TRIPLEX, 2.6 * escala, NEGRO, 5 * escala, AA)
    cv2.line(img, p(380, 50), p(450, 140), NEGRO, 9 * escala, AA)
    cv2.line(img, p(450, 50), p(380, 140), NEGRO, 9 * escala, AA)
    cv2.circle(img, p(380, 50), 14 * escala, NEGRO, -1, AA)
    cv2.circle(img, p(450, 50), 14 * escala, NEGRO, -1, AA)

    # 3. TEXTURA: figuras al azar en la banda de arriba a la derecha y en la de abajo.
    #    Semilla fija -> siempre las mismas figuras (en la plantilla y en todas las tarjetas impresas).
    #    Al azar para que la tarjeta no sea simétrica: si lo fuera, SIFT podría encajarla del revés.
    rng = np.random.default_rng(7)
    for x0, y0, x1, y1, n in [(480, 30, 820, 175, 30), (30, 470, 820, 575, 60)]:
        for _ in range(n):
            cx, cy = rng.uniform(x0 + 15, x1 - 15), rng.uniform(y0 + 15, y1 - 15)
            r = rng.uniform(6, 16)
            forma = rng.integers(3)
            if forma == 0:      # círculo relleno
                cv2.circle(img, p(cx, cy), int(r * escala), NEGRO, -1, AA)
            elif forma == 1:    # cuadrado girado (solo el borde)
                caja = cv2.boxPoints(((cx * escala, cy * escala), (2 * r * escala, 2 * r * escala), rng.uniform(0, 90)))
                cv2.polylines(img, [np.int32(caja)], True, NEGRO, 3 * escala, AA)
            else:               # triángulo relleno
                ang = rng.uniform(0, 2 * np.pi) + np.array([0, 2.1, 4.2])
                pts = np.stack([cx + r * np.cos(ang), cy + r * np.sin(ang)], 1) * escala
                cv2.fillPoly(img, [np.int32(pts)], NEGRO, AA)

    # 4. PENTAGRAMA: 5 líneas finas (3 px), separadas SEPARACION_LINEAS
    for k in range(5):
        y = y_posicion(2 * k)
        cv2.line(img, p(60, y), p(780, y), NEGRO, 3 * escala, AA)

    # Clave de percusión: dos barras gruesas en el centro del pentagrama
    cv2.rectangle(img, p(90, y_posicion(6)), p(100, y_posicion(2)), NEGRO, -1)
    cv2.rectangle(img, p(112, y_posicion(6)), p(122, y_posicion(2)), NEGRO, -1)

    # 5. LA NOTA (no se dibuja en la plantilla)
    if instrumento is not None:
        ins = next(i for i in config.INSTRUMENTOS if i['nombre'] == instrumento)
        x, y = config.NOTA_X, y_posicion(config.POSICIONES[instrumento])

        # Línea adicional: si la nota está en una línea por encima del pentagrama (p = 10), se le dibuja su rayita
        if config.POSICIONES[instrumento] >= 10:
            cv2.line(img, p(x - 40, y_posicion(10)), p(x + 40, y_posicion(10)), NEGRO, 3 * escala, AA)

        # Cabeza: ✕ para los platillos (charles y platillo), elipse rellena para los tambores (como en las partituras reales).
        # Trazos de la ✕ GRUESOS (14 px): desbloqueo.py busca la cabeza como lo más gordo de la columna de la nota
        if ins['tipo'] in ('platillo', 'charles'):
            cv2.line(img, p(x - 17, y - 17), p(x + 17, y + 17), NEGRO, 14 * escala, AA)
            cv2.line(img, p(x - 17, y + 17), p(x + 17, y - 17), NEGRO, 14 * escala, AA)
            x_plica = x + 17
        else:
            cv2.ellipse(img, p(x, y), (22 * escala, 16 * escala), -20, 0, 360, NEGRO, -1, AA)
            x_plica = x + 20
        cv2.line(img, p(x_plica, y - 4), p(x_plica, y - 120), NEGRO, 3 * escala, AA)   # plica (fina, 3 px)

        # Nombre pequeño abajo a la derecha, para que las personas sepan qué tarjeta es (SIFT no lo necesita)
        cv2.putText(img, instrumento, p(650, 450), cv2.FONT_HERSHEY_SIMPLEX, 0.8 * escala, NEGRO, 2 * escala, AA)
    return img


# PDF PARA IMPRIMIR: python tarjetas.py
# Crea tarjetas/tarjetas.pdf con una tarjeta por hoja A4 apaisada (imprimir al 100 %, sin "ajustar a la página").
# Una tarjeta por instrumento: si la contraseña repite un instrumento, se enseña la misma tarjeta dos veces.
if __name__ == '__main__':
    import matplotlib
    matplotlib.use('Agg')                    # sin ventana: solo queremos el archivo
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    carpeta = os.path.join(os.path.dirname(__file__), '..', 'tarjetas')
    os.makedirs(carpeta, exist_ok=True)
    with PdfPages(os.path.join(carpeta, 'tarjetas.pdf')) as pdf:
        for ins in config.INSTRUMENTOS:
            img = dibujar_tarjeta(ins['nombre'], escala=3)
            cv2.imwrite(os.path.join(carpeta, f"{ins['nombre'].replace(' ', '')}.png"), img)
            fig = plt.figure(figsize=(11.69, 8.27))          # A4 apaisado en pulgadas
            fig.add_axes([0, 0, 1, 1]).imshow(img, cmap='gray', vmin=0, vmax=255, interpolation='lanczos')
            plt.axis('off')
            pdf.savefig(fig, dpi=300)
            plt.close(fig)
    print('Creado tarjetas/tarjetas.pdf')

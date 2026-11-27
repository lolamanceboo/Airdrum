"""
OBJETIVO

Ampliación: filtro de partículas como seguidor alternativo a Kalman.
Sigue la posición y la velocidad de cada bola, igual que Kalman, y tiene sus mismos métodos
(predecir, corregir, estado, perdido, reiniciar). Así actualizar_trackers() de kalman.py sirve
para los dos y en main.py se cambia de uno a otro con la tecla 'k'.

    Kalman:     UNA estimación (media + incertidumbre gaussiana) y lo resuelve con fórmulas
    Partículas: MUCHAS hipótesis (300 partículas), cada una con su (x, y, vx, vy)
                -> la estimación es la media de todas
"""

import numpy as np
import config      


class TrackerParticulas:
    def __init__(self):
        # Matriz de 300 filas x 4 columnas: cada fila es una partícula = una hipótesis de (x, y, vx, vy)
        self.p = np.zeros((config.N_PARTICULAS, 4))
        self.iniciado = False      # todavía no ha visto la bola
        self.frames_sin_ver = 0    # frames seguidos sin detección (para saber si se ha perdido)

    # 1. PREDECIR: dónde estará la bola en este frame, ANTES de mirar la detección
    def predecir(self):
        if not self.iniciado:
            return None
        n = config.N_PARTICULAS

        # 1.1 Modelo de movimiento (el mismo que Kalman, velocidad constante): cada partícula avanza con su velocidad
        self.p[:, 0] += self.p[:, 2]     # x = x + vx
        self.p[:, 1] += self.p[:, 3]     # y = y + vy

        # 1.2 Ruido aleatorio (gaussiano, media 0): cada partícula se mueve un poco distinto que las demás
        #     - en la posición (3 px): la bola no sigue exactamente el modelo
        #     - en la velocidad (5 px/frame): al golpear la baqueta cambia de dirección de golpe;
        #       sin este ruido todas las partículas tendrían la misma velocidad y no podrían seguir ese cambio
        self.p[:, 0:2] += np.random.normal(0, config.P_RUIDO_POS, (n, 2))
        self.p[:, 2:4] += np.random.normal(0, config.P_RUIDO_VEL, (n, 2))

        # Devolvemos la posición media (actualizar_trackers la usa para asignar cada detección a su tracker)
        return float(self.p[:, 0].mean()), float(self.p[:, 1].mean())

    # 2. CORREGIR con la detección (pesar + remuestrear)
    def corregir(self, medida):
        # Si no hemos visto la bola en este frame -> no corregimos: las partículas se quedan
        #         como las dejó predecir() (cada vez más separadas: cada vez estamos menos seguras de dónde está)
        if medida is None:
            self.frames_sin_ver += 1
            return
        n = config.N_PARTICULAS

        # Si es la primera vez que la vemos -> repartimos las 300 partículas alrededor de la detección,
        #         con velocidad cerca de 0 (todavía no sabemos hacia dónde va)
        if not self.iniciado:
            self.p[:, 0] = medida[0] + np.random.normal(0, config.P_RUIDO_POS, n)
            self.p[:, 1] = medida[1] + np.random.normal(0, config.P_RUIDO_POS, n)
            self.p[:, 2:4] = np.random.normal(0, config.P_RUIDO_VEL, (n, 2))
            self.iniciado = True

        # Si ya la seguíamos -> pesar y remuestrear
        else:
            # 2.1 PESAR: el peso de cada partícula es una campana de Gauss de su distancia a la detección
            #     peso = exp(-d² / (2·sigma²))   con sigma = 10 px
            #       d = 0     -> peso 1     (justo encima de la detección)
            #       d = 10 px -> peso 0.61
            #       d = 30 px -> peso 0.01  (casi nada)
            d2 = (self.p[:, 0] - medida[0]) ** 2 + (self.p[:, 1] - medida[1]) ** 2   # distancia al cuadrado
            pesos = np.exp(-d2 / (2 * config.P_SIGMA_MEDIDA ** 2)) + 1e-12   # +1e-12 para que nunca sumen 0
            pesos /= pesos.sum()   # normalizamos: que sumen 1, para usarlos como probabilidades

            # 2.2 REMUESTREAR: sorteamos 300 índices al azar, cada uno con probabilidad = su peso.
            #     Las partículas con mucho peso salen varias veces (se copian) y las de poco peso no salen (desaparecen).
            #     Sin esto, al cabo de unos frames casi todas tendrían peso 0 y no servirían para nada
            indices = np.random.choice(n, n, p=pesos)
            self.p = self.p[indices]

        self.frames_sin_ver = 0

    # 3. ESTIMAR: la posición y velocidad de la bola son la media de todas las partículas
    def estado(self):
        x, y, vx, vy = self.p.mean(axis=0)   # axis=0: media de cada columna
        return float(x), float(y), float(vx), float(vy)

    # 4. ¿SE HA PERDIDO? Si no ha empezado o lleva más de 15 frames sin ver la bola
    def perdido(self):
        return not self.iniciado or self.frames_sin_ver > config.MAX_FRAMES_PERDIDA

    # Empezar de cero (cuando la bola se pierde y vuelve a aparecer)
    def reiniciar(self):
        self.__init__()


# PRUEBA: python particulas.py
# Comparación de Kalman y partículas sin cámara, con una trayectoria inventada de la que sabemos la posición real:
#   - la bola da 3 golpes: baja rápido (12 px/frame), rebota y sube despacio (6 px/frame)
#   - a la posición real le sumamos ruido (2 px), como si fuera la detección
#   - en dos tramos de 4 frames quitamos la medida (None), como si la bola se perdiera;
#     el primero justo en el rebote, que es el caso más difícil
# Esperamos que los dos sigan la bola con pocos píxeles de error y que, cuando se pierde,
# sigan prediciendo (con más error justo en el rebote, porque el modelo cree que sigue bajando).
# Saca por consola el error medio, el error máximo y el tiempo por frame de cada uno,
# y guarda la gráfica en comparacion_kalman_particulas.png (para el informe)
if __name__ == '__main__':
    import time
    import matplotlib.pyplot as plt
    from kalman import TrackerKalman

    np.random.seed(0)   # semilla fija: así cada vez que lo ejecutamos sale lo mismo

    # 1) Trayectoria real: 90 frames = 3 golpes de 30 frames
    real = []
    x, y = 200.0, 150.0
    for f in range(90):
        if f % 30 < 10:
            vy = 12      # 10 frames bajando rápido
        else:
            vy = -6      # 20 frames subiendo despacio
        x += 2           # y se va moviendo un poco a la derecha
        y += vy
        real.append((x, y))
    real = np.array(real)

    # 2) Medidas: la posición real + ruido, y None en los frames en los que "se pierde" la bola
    perdidos = list(range(9, 13)) + list(range(55, 59))
    medidas = []
    for f in range(90):
        if f in perdidos:
            medidas.append(None)
        else:
            medidas.append((real[f, 0] + np.random.normal(0, 2), real[f, 1] + np.random.normal(0, 2)))

    # 3) Pasamos las mismas medidas por los dos trackers
    resultados = {}
    for nombre, Tracker in [('Kalman', TrackerKalman), ('Partículas', TrackerParticulas)]:
        # Lo repetimos 20 veces para que el tiempo por frame sea fiable (una sola vez dura muy poco y varía mucho)
        t0 = time.time()
        for repeticion in range(20):
            t = Tracker()
            estimados = []
            for m in medidas:
                t.predecir()
                t.corregir(m)
                estimados.append(t.estado()[:2])      # nos quedamos con (x, y)
        ms = (time.time() - t0) / (20 * len(medidas)) * 1000
        estimados = np.array(estimados)
        error = np.hypot(estimados[:, 0] - real[:, 0], estimados[:, 1] - real[:, 1])   # distancia a la posición real
        resultados[nombre] = (estimados, error)
        print(f'{nombre:11s}  error medio = {error.mean():4.1f} px   error máximo = {error.max():4.1f} px   {ms:.2f} ms/frame')

    # 4) Gráfica: arriba la posición y de la bola, abajo el error de cada tracker
    frames = np.arange(90)
    fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(9, 6))
    ax1.plot(frames, real[:, 1], 'k-', label='Real')
    ax1.plot([f for f in frames if medidas[f]], [medidas[f][1] for f in frames if medidas[f]], 'k.', label='Medidas')
    for nombre, (estimados, error) in resultados.items():
        ax1.plot(frames, estimados[:, 1], label=nombre)
        ax2.plot(frames, error, label=nombre)
    for ax in (ax1, ax2):
        ax.axvspan(9, 12, color='gray', alpha=0.2)     # tramos sin medida (bola perdida)
        ax.axvspan(55, 58, color='gray', alpha=0.2)
    ax1.invert_yaxis()                                 # en la imagen la y crece hacia abajo
    ax1.set_ylabel('y (px)')
    ax1.set_title('Seguimiento de un golpe (zonas grises: bola perdida)')
    ax1.legend()
    ax2.set_xlabel('frame')
    ax2.set_ylabel('error (px)')
    ax2.legend()
    plt.tight_layout()
    plt.savefig('comparacion_kalman_particulas.png', dpi=150)
    plt.show()
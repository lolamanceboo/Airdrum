"""
OBJETIVO

Calibrar la cámara (offline, antes de ejecutar AirDrum) con las fotos de imagenes_calibracion/ y guardar
el resultado en calibracion.npz. Es lo mismo que en el Lab 2:

    esquinas del damero en 3D (las conocemos) + esquinas en la imagen (las detectamos) -> calibrateCamera

Obtenemos:
    K: matriz intrínseca (fx, fy, cx, cy en píxeles)
    dist: coeficientes de distorsión (k1, k2, p1, p2, k3)
    RMS: error de reproyección -> < 1 px bien, < 0,5 px muy bien
"""

import glob
import cv2
import numpy as np

DAMERO = (8, 6)        # esquinas interiores, igual que en captura_calibracion.py
TAM_CUADRO = 25.0      # lado de un cuadrado del damero impreso, en mm (medirlo con regla)
CARPETA = 'imagenes_calibracion'

# Criterio para afinar las esquinas: para a las 30 iteraciones o si se mueve menos de 0.001 px
criterios = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001)

# 1. PUNTOS 3D: coordenadas de las esquinas en el damero (z = 0 porque el damero es plano)
#    (0, 0, 0), (25, 0, 0), (50, 0, 0)... -> al multiplicar por TAM_CUADRO el resultado queda en mm
objp = np.zeros((DAMERO[0] * DAMERO[1], 3), np.float32)
objp[:, :2] = np.mgrid[0:DAMERO[0], 0:DAMERO[1]].T.reshape(-1, 2) * TAM_CUADRO

puntos_3d = []   # esquinas en el mundo real (iguales para todas las fotos)
puntos_2d = []   # esquinas en la imagen
nombres = []

# 2. PUNTOS 2D: buscar las esquinas en cada foto
for ruta in sorted(glob.glob(f'{CARPETA}/*.png')):
    img = cv2.imread(ruta)
    gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    encontrado, esquinas = cv2.findChessboardCorners(gris, DAMERO, None)
    if not encontrado:
        print(f'{ruta}: no se encuentra el damero, se descarta')
        continue
    # Afinar cada esquina con precisión subpíxel buscando en una ventana de 11x11 a su alrededor
    esquinas = cv2.cornerSubPix(gris, esquinas, (11, 11), (-1, -1), criterios)
    puntos_3d.append(objp)
    puntos_2d.append(esquinas)
    nombres.append(ruta)

print(f'Fotos válidas: {len(nombres)}')
tam_imagen = gris.shape[::-1]   # shape es (alto, ancho): le damos la vuelta -> (ancho, alto)

# 3. CALIBRACIÓN
# Devuelve el RMS, K, dist y la rotación (rvecs) y traslación (tvecs) del damero en cada foto.
# CALIB_FIX_K3: k3 = 0 para que no sobreajuste (un modelo con más coeficientes no baja el error y puede deformar los bordes)
rms, K, dist, rvecs, tvecs = cv2.calibrateCamera(puntos_3d, puntos_2d, tam_imagen, None, None,
                                                 flags=cv2.CALIB_FIX_K3)
print(f'\nRMS del error de reproyección: {rms:.3f} px')
print('Matriz intrínseca K:\n', K)
print('Coeficientes de distorsión:', dist.ravel())

# 4. ERROR DE CADA FOTO: reproyectamos los puntos 3D con lo que hemos calibrado y medimos la distancia
#    a las esquinas detectadas. Si una foto sale mucho más alta que las demás, se borra y se repite
print('\nError por foto (de mayor a menor):')
errores = []
for i in range(len(nombres)):
    proyectadas, _ = cv2.projectPoints(puntos_3d[i], rvecs[i], tvecs[i], K, dist)
    diferencias = puntos_2d[i].reshape(-1, 2) - proyectadas.reshape(-1, 2)
    error = np.sqrt(np.mean(np.sum(diferencias ** 2, axis=1)))   # RMS de esta foto: raíz de la media de dx² + dy²
    errores.append((error, nombres[i]))
for error, nombre in sorted(errores, reverse=True):
    print(f'  {nombre}: {error:.3f} px')

# 5. GUARDAR el resultado para camara.py
np.savez('calibracion.npz', K=K, dist=dist, rms=rms, tam_imagen=tam_imagen)
print('\nGuardado en calibracion.npz')

# 6. COMPROBACIÓN: corregimos una foto igual que en camara.py (tabla de correspondencia una vez + remap)
#    y guardamos la original y la corregida juntas (antes_despues.png, para el informe)
mapa_x, mapa_y = cv2.initUndistortRectifyMap(K, dist, None, K, tam_imagen, cv2.CV_32FC1)
img = cv2.imread(nombres[0])
corregida = cv2.remap(img, mapa_x, mapa_y, cv2.INTER_LINEAR)
comparacion = np.hstack([img, corregida])        # una al lado de la otra
cv2.imwrite('antes_despues.png', comparacion)
cv2.imshow('Original | Corregida', comparacion)
cv2.waitKey(0)
cv2.destroyAllWindows()

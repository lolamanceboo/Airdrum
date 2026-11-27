# AirDrum 🥁

Batería virtual que se toca en el aire delante de la cámara del móvil, con dos baquetas que tienen una bola verde fosforito en la punta. Antes de tocar hay que desbloquearla chocando las baquetas por encima de la cabeza en un orden concreto.

Proyecto final de **Visión por Ordenador I** (iMAT, Comillas ICAI) – Grupo 3.

## Cómo funciona

```
Móvil ─► camara.py ─► deteccion.py ─► kalman.py / particulas.py ─┬─► desbloqueo.py (bloqueado)
         quita la      MOG2 + color     sigue cada bola:          │
         distorsión    → centros        (x, y, vx, vy)            └─► bateria.py (desbloqueado)
```

1. **Cámara y calibración:** la imagen del móvil (640 × 480, 60 FPS) se corrige con la calibración hecha con un damero (`remap` con mapas calculados una sola vez).
2. **Detección:** píxeles que se mueven (sustracción de fondo **MOG2**) y que son verdes (umbral en **HSV**), limpiados con apertura y cierre. Las dos manchas más grandes son las bolas.
3. **Seguimiento:** un **filtro de Kalman** por baqueta (modelo de velocidad constante) suaviza la posición, estima la velocidad y sigue prediciendo si la bola se pierde unos frames. Como extra, un **filtro de partículas** programado desde cero con NumPy, intercambiable con la tecla `k`.
4. **Desbloqueo:** un choque es cuando las dos bolas están por encima de la cabeza y muy juntas. Se apunta en qué tercio de la imagen ocurre (izquierda, centro o derecha) y, al cuarto choque, se compara con la contraseña. Si falla, se bloquea unos segundos.
5. **Batería:** un golpe es cuando la bola cruza hacia abajo la línea del parche de un instrumento lo bastante rápido. El volumen depende de la velocidad.

## Requisitos

- Python 3.9 o superior
- Un móvil como webcam con [DroidCam](https://www.dev47apps.com/) o [Iriun Webcam](https://iriun.com/) (mejor por USB)
- Dos baquetas con una bola verde fosforito en la punta

```bash
pip install -r requirements.txt
```

## Uso

### 1. Calibración (solo una vez por cámara)

Ya está hecha: el resultado está en `calibracion/calibracion.npz`. Para repetirla con otra cámara:

```bash
cd calibracion
python captura_calibracion.py   # c = guardar foto, d = activar/desactivar damero, q = salir
python calibracion.py           # calcula K y la distorsión, y guarda calibracion.npz
```

Hay que cambiar `FUENTE`, `DAMERO` (esquinas interiores) y `TAM_CUADRO` (mm) al principio de los scripts.

### 2. Ejecutar AirDrum

```bash
cd src
python main.py
```

Si no se abre el móvil, cambia `FUENTE` en `src/config.py` (`0`, `1` o `2`).

| Tecla | Acción |
|---|---|
| `q` | Salir |
| `k` | Cambiar entre Kalman y filtro de partículas |
| `b` | Volver a bloquear |

**Contraseña por defecto:** izquierda → centro → derecha → centro (`CONTRASENA` en `config.py`).

### Probar cada parte por separado

Cada módulo tiene su propia prueba:

```bash
python camara.py      # cámara corregida y FPS
python deteccion.py   # máscaras de detección (clic = valor HSV del píxel)
python kalman.py      # seguimiento con Kalman, recorrido y velocidad
python desbloqueo.py  # solo el desbloqueo
python bateria.py     # solo la batería, sin desbloqueo
python particulas.py  # comparación Kalman vs partículas (gráfica)
```

## Estructura

```
AirDrum/
├── calibracion/
│   ├── captura_calibracion.py   # captura de fotos del damero
│   ├── calibracion.py           # calibración de la cámara
│   ├── imagenes_calibracion/    # fotos usadas
│   ├── calibracion.npz          # K y coeficientes de distorsión
│   └── antes_despues.png        # imagen original frente a corregida
├── sonidos/                     # caja, tom1, tom2, platillo y charles (.wav)
└── src/
    ├── config.py                # todos los parámetros ajustables
    ├── camara.py                # captura y corrección de la distorsión
    ├── deteccion.py             # MOG2 + color HSV + morfología
    ├── kalman.py                # tracker de Kalman y asociación de detecciones
    ├── particulas.py            # filtro de partículas (extra)
    ├── desbloqueo.py            # desbloqueo con memoria por choques
    ├── bateria.py               # golpes, sonido y dibujo de la batería
    └── main.py                  # programa principal
```

## Ajustes

Todos los números ajustables están en `src/config.py`: rango de color, parámetros de MOG2, Q y R de Kalman, posición de los instrumentos, umbral de velocidad del golpe, contraseña y parámetros del filtro de partículas.

## Vídeo

Vídeo de demostración: *(enlace pendiente)*

## Autoras

- Jimena Zubizarreta Gómez 
- Lola Mancebo Olivares

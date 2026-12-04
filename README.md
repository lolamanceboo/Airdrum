# AirDrum 🥁

Batería virtual que se toca en el aire delante de la cámara del móvil, con dos baquetas que tienen una bola verde fosforito en la punta. Antes de tocar hay que desbloquearla enseñando a la cámara, en orden, 4 tarjetas de partitura (impresas o en la pantalla de otro móvil): la contraseña es una melodía. Una vez desbloqueada, se puede tocar libre o jugar al **modo ritmo**, un minijuego tipo Guitar Hero en el que los tambores se van encendiendo al ritmo de una canción.

Proyecto final de **Visión por Ordenador I** (iMAT, Comillas ICAI) – Grupo 3.

## Cómo funciona

```mermaid
flowchart TD
    A["📱 Móvil (DroidCam, 640×480 a 60 FPS)"] --> B["<b>camara.py</b><br/>quita la distorsión con la calibración"]
    B --> C["<b>deteccion.py</b><br/>MOG2 + color HSV → centro de cada bola"]
    C --> D["<b>kalman.py</b> o <b>particulas.py</b> (tecla k)<br/>sigue cada bola: x, y, vx, vy"]
    D --> E{"¿Desbloqueado?"}
    E -- "No" --> F["<b>desbloqueo.py</b><br/>lee las tarjetas de partitura"]
    E -- "Sí" --> G["<b>bateria.py</b><br/>golpes, sonido y dibujo"]
    G -- "tecla m" --> H["<b>ritmo.py</b><br/>minijuego de ritmo"]
```

1. **Cámara y calibración:** la imagen del móvil (640 × 480, 60 FPS) se corrige con la calibración hecha con un damero (`remap` con mapas calculados una sola vez).
2. **Detección:** píxeles que se mueven (sustracción de fondo **MOG2**) y que son verdes (umbral en **HSV**), limpiados con apertura y cierre. Las dos manchas más grandes son las bolas.
3. **Seguimiento:** un **filtro de Kalman** por baqueta (modelo de velocidad constante) suaviza la posición, estima la velocidad y sigue prediciendo si la bola se pierde unos frames. Como extra, un **filtro de partículas** programado desde cero con NumPy, intercambiable con la tecla `k`.
4. **Desbloqueo (lectura de partituras):** cada tarjeta es un pentagrama en clave de sol con una nota (Do, Re, Mi…), y la altura de la nota dice cuál es.
   - **SIFT + homografía (RANSAC):** reconoce la tarjeta en el frame comparándola con una plantilla y la endereza con `warpPerspective`.
   - **Otsu + Canny + Hough:** encuentra las 5 líneas del pentagrama y mide su separación.
   - **Transformada de distancia:** localiza la cabeza de la nota, que es lo más grueso de su columna. Su altura respecto a las líneas da la nota.
   - **Decodificador:** una tarjeta se acepta si se lee igual durante 8 frames seguidos. Para la siguiente hay que quitarla o pasar a otra nota (en el móvil basta con deslizar). Con 4 tarjetas aceptadas se compara con la contraseña: si acierta, AirDrum toca la melodía (sintetizada con NumPy); si falla, se bloquea 3 s. La memoria se borra tras 10 s sin tarjetas o con la tecla `r`.
   - SIFT solo se ejecuta mientras AirDrum está bloqueado, para no perder FPS al tocar.
5. **Batería:**
   - **Tambores** (caja, tom 1 y tom 2): un golpe es cuando la bola cruza hacia abajo la línea del parche lo bastante rápido (velocidad de Kalman mayor que `VEL_GOLPE`). Si en un frame cruza dos parches, suena el que tiene la bola más centrada.
   - **Platillos** (platillo y charles): se golpean de lado o en diagonal, así que cada uno tiene una **franja** (todo lo que queda a la izquierda del tom 1 o a la derecha del tom 2, desde `Y_MIN_PLATILLOS` hacia abajo). Suena si la bola se mueve dentro de su franja lo bastante rápido y en cualquier dirección, salvo hacia arriba, y no vuelve a sonar hasta que la baqueta frena, sube o sale de la franja.
   - **Volumen según la fuerza:** cuanto más rápido es el golpe, más alto suena. Va en línea recta desde `VOLUMEN_MINIMO` (el golpe más lento que cuenta) hasta el máximo (a `VEL_MAXIMA` o más).
   - **Antirrebote:** una misma baqueta no puede sonar dos veces en menos de 0,12 s.
6. **Modo ritmo (tecla `m`):** suena una canción en versión "8 bits" sintetizada con NumPy (clásicos de dominio público) y el tambor que toca **se enciende en neón** un poco antes de su momento. Al golpearlo, sale **PERFECTO** (a menos de 0,15 s, 100 puntos), **BIEN** (a menos de 0,35 s, 50 puntos) o **FALLO**. Se cuentan los puntos, el combo y el récord, y al final sale el % de aciertos y el desfase medio de los golpes (para ajustar `LATENCIA`).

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

### 2. Tarjetas del desbloqueo

```bash
cd src
python tarjetas.py   # crea tarjetas/tarjetas.pdf (una por hoja A4 apaisada) y tarjetas/Do.png, Re.png...
```

- **Impresas:** al 100 %, sin "ajustar a la página", y en papel mate para evitar reflejos.
- **En otro móvil:** abre los PNG en la galería con el móvil en horizontal y el brillo al máximo. Acércalo a la cámara (unos 30–40 cm) y desliza de una nota a la siguiente.

### 3. Ejecutar AirDrum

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
| `r` | Bloqueado: borrar las tarjetas que se llevan · Modo ritmo: repetir la canción |
| `d` | Ver las máscaras de detección (color, MOG2 y final) con la zona de cada instrumento |
| `m` | Cambiar entre tocar libre y el modo ritmo (solo desbloqueado) |
| `1`, `2`, `3`, `4` | Modo ritmo: elegir canción |

**Contraseña por defecto:** Do → Mi → Sol → La (`CONTRASENA` en `config.py`).

| Nota | Dónde está (clave de sol) |
|---|---|
| Do | línea adicional por debajo |
| Re | justo debajo de la 1ª línea |
| Mi | 1ª línea |
| Fa | 1er espacio |
| Sol | 2ª línea |
| La | 2º espacio |
| Si | 3ª línea |

### 4. Modo ritmo

Con AirDrum desbloqueado, pulsa `m` (con la ventana del juego seleccionada). Hay una cuenta atrás de 4 tiempos y empieza la canción: golpea cada tambor cuando se encienda.

| Tecla | Canción | Dificultad |
|---|---|---|
| `1` | *En la gruta del rey de la montaña* (Grieg, 1875) | Fácil: un golpe cada 2 tiempos |
| `2` | *Korobeiniki* (popular rusa, 1861; la de Tetris) | Media: ritmo de rock con charles, caja y toms |
| `3` | *Can-Can* (Offenbach, 1858) | Difícil: un golpe en cada tiempo y más rápido |
| `4` | *Cumpleaños feliz* (Hill, 1893) | Fácil: vals (compás de 3 tiempos) |

Las canciones están en `src/canciones.py`: cada una tiene su melodía, su bajo y los golpes que hay que tocar, compás a compás, así que se pueden añadir más. Si al acabar la pantalla final dice que los golpes llegan de media tarde o pronto, se ajusta `LATENCIA` en `config.py`.

### Probar cada parte por separado

Cada módulo tiene su propia prueba:

```bash
python camara.py      # cámara corregida y FPS
python deteccion.py   # máscaras de detección (color, MOG2 y final); g = guardar la secuencia de imágenes
python kalman.py      # seguimiento con Kalman, recorrido y velocidad
python tarjetas.py    # genera el PDF de las tarjetas
python desbloqueo.py  # solo el desbloqueo, con los pasos (tarjeta enderezada, líneas, nota); g = guardar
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
├── tarjetas/                    # tarjetas del desbloqueo (PDF para imprimir y PNG para el móvil)
└── src/
    ├── config.py                # todos los parámetros ajustables
    ├── camara.py                # captura y corrección de la distorsión
    ├── deteccion.py             # MOG2 + color HSV + morfología
    ├── kalman.py                # tracker de Kalman y asociación de detecciones
    ├── particulas.py            # filtro de partículas (extra)
    ├── interfaz.py              # piezas de dibujo comunes (barra superior, paneles, etiquetas)
    ├── tarjetas.py              # dibujo de las tarjetas de partitura y PDF
    ├── desbloqueo.py            # lectura de tarjetas (SIFT + Hough) y decodificador con memoria
    ├── bateria.py               # golpes (tambores y platillos), volumen según la fuerza y dibujo de la batería
    ├── canciones.py             # canciones del modo ritmo (melodía, bajo y golpes)
    ├── ritmo.py                 # modo ritmo: música 8 bits, tambores que se encienden y puntuación
    └── main.py                  # programa principal
```

## Ajustes

Todos los números ajustables están en `src/config.py`: rango de color, parámetros de MOG2, Q y R de Kalman, posición de los instrumentos, umbral de velocidad del golpe, volumen según la fuerza (`VEL_MAXIMA`, `VOLUMEN_MINIMO`), franjas de los platillos (`zona` de cada platillo e `Y_MIN_PLATILLOS`), contraseña, parámetros de SIFT, Hough y el decodificador, parámetros del filtro de partículas y del modo ritmo (ventanas de PERFECTO y BIEN, `ENCENDIDO_ANTES`, `LATENCIA` y volúmenes).

## Vídeo

Vídeo de demostración: [videodemoAirdrum.mp4](https://upcomillas-my.sharepoint.com/:v:/r/personal/202405797_alu_comillas_edu/Documents/Datos%20adjuntos/videodemoAirdrum.mp4?d=wf42ae35278e344b6808a7db149d71c5a&csf=1&web=1&e=kZY7Uk) (también en `Link al vídeo.pdf`)

## Autoras

- Jimena Zubizarreta Gómez 
- Lola Mancebo Olivares
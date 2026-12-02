"""
OBJETIVO 

Detectar en cada frame las dos bolas verdes de las baquetas y sacar de cada una 
su centro y su bounding box. Combinamos 4 técnicas: 

    sustracción de fondo (MOG2) + segmentación por color (HSV) + morfología + componentes conexas  
"""

import cv2
import numpy as np
import config 


class Detector:
    def __init__(self):
        # Creamos MOG2 (Se crea una sola vez porque tiene que ir aprendiendo el fondo frame a frame)
        self.mog2 = cv2.createBackgroundSubtractorMOG2(history=config.MOG2_HISTORY, # cuántos frames recuerda para construir el fondo (500) 
                                                       varThreshold=config.MOG2_VAR_THRESHOLD, # cuánto puede cambiar un píxel y seguir siendo fondo (16); más alto = detecta menos 
                                                       detectShadows=False) # sin sombras en gris (127), solo queremos blanco (se mueve) o negro (fondo) 

        # Kernel para la apertura y el cierre: elíptico de 5x5 porque las bolas son redondas 
        self.kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (config.TAM_KERNEL, config.TAM_KERNEL))

        # Guardamos las máscaras de cada paso para poder enseñarlas en la prueba del final
        self.movimiento = None
        self.color = None
        self.mascara = None

    def procesar(self, frame):
        """
        Devuelve una lista con hasta 4 candidatas a ser las bolas de las baquetas. 
        Cada bola es un diccionario con 'centro' (x, y) y 'caja' (x, y, ancho, alto) y 'area'.
        """

        # 1. MOG2 (máscara de movimiento): modela cada píxel del fondo con una mezcla de gaussianas 
        
        #       - se parece -> es fondo -> 0 (negro)
        #       - no se parece -> se mueve -> 255 (blanco) 
        # Objetivo: eliminar las cosas verdes de la habitacion que estén quietas 
        movimiento = self.mog2.apply(frame)
        self.movimiento = movimiento

        # 2. SEGMENTACIÓN POR COLOR EN HSV (máscara de verde)

        # Pasar de BGR a HSV: H = qué color es, S = cuánto color tiene, V = cuánta luz 
        # Al separar color de la luz, el verde sigue siendo verde con más o menos luz 
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV) 
        color = np.zeros(hsv.shape[:2], np.uint8) # máscara vacía (todo negro) del tamaño de la imagen 
        for bajo, alto in config.RANGOS_COLOR:
            color = cv2.bitwise_or(color, cv2.inRange(hsv, bajo, alto)) # Poner a 255 los píxeles dentro del rango y a 0 el resto 
        self.color = color

        # 3. COMBINACIÓN DE LAS DOS MÁSCARAS 

        mascara = cv2.bitwise_and(color, movimiento) # solo queda blanco lo que es verde Y además se mueve 

        # 4. LIMPIEZA MORFOLÓGICA 

        # Apertura = erosión + dilatación: la erosión borra los puntitos sueltos (ruido) más pequeños que el kernel 
        #                                  y la dilatación devuelve la bola a su tamaño. 
        mascara = cv2.morphologyEx(mascara, cv2.MORPH_OPEN, self.kernel) 

        # Cierre = dilatación + erosión: rellena los huecos dentro de la bola sin que crezca. Primero apertura, y 
        #                                luego cierre: si no, el cierre podría juntar ruido con la bola. 
        mascara = cv2.morphologyEx(mascara, cv2.MORPH_CLOSE, self.kernel) 
        self.mascara = mascara

        # 5. COMPONENTES CONEXAS: Agrupa los píxeles blancos que se tocan en manchas y numera cada una. Devuelve: 
        #       n: número de manchas (contando el fondo) 
        #       stats: de cada mancha: x, y, ancho, alto (su bounding box) y área en píxeles 
        #       centros: el centro de cada mancha (la posición de la bola) 

        n, etiquetas, stats, centros = cv2.connectedComponentsWithStats(mascara)
        bolas = []
        for i in range(1, n): # empezamos en 1 porque la etiqueta 0 es el fondo
            x, y, w, h, area = stats[i]
            if area >= config.AREA_MINIMA: # descartamos manchas con un área inferior al mínimo establecido de 15 píxeles
                bolas.append({'centro': (float(centros[i][0]), float(centros[i][1])),
                              'caja': (int(x), int(y), int(w), int(h)),
                              'area': int(area)})

        # 6. ELEGIR LAS BOLAS 

        # Ordena de mayor a menor área y devuelve hasta 4 candidatas (no solo 2). Si una mancha de ruido es más
        # grande que la bola de verdad, con solo 2 la bola se quedaba fuera y el tracker la perdía. Con 4,
        # actualizar_trackers (kalman.py) elige para cada baqueta la candidata más cercana a su predicción
        bolas.sort(key=lambda b: b['area'], reverse=True)
        return bolas[:4]


# PRUEBA: python deteccion.py
# Para probar este archivo solo (sin Kalman ni batería) ponemos algo verde QUIETO (por ejemplo un pósit
# en la pared) y movemos las DOS baquetas delante de la cámara. Esperamos ver:
#   - máscara de color: el pósit y las dos bolas (las tres cosas son verdes)
#   - máscara de MOG2: las baquetas y nosotras (todo lo que se mueve)
#   - máscara final: SOLO las dos bolas -> el pósit no se mueve y nosotras no somos verdes
# Ojo: al arrancar hay que esperar 5-10 s quietas, porque MOG2 todavía no ha aprendido el fondo
# Teclas: g = guardar las imágenes de cada paso (para el informe)   q = salir 
if __name__ == '__main__':
    from camara import Camara
    cam = Camara()
    detector = Detector()
    n = 0   # número de veces que hemos guardado (para no sobrescribir las imágenes)

    while True:
        frame = cam.leer()
        if frame is None:
            break
        bolas = detector.procesar(frame)

        # Resultado: el frame con la bounding box (verde) y el centro (azul) de cada bola
        resultado = frame.copy()
        for b in bolas:
            x, y, w, h = b['caja']
            cv2.rectangle(resultado, (x, y), (x + w, y + h), (0, 255, 0), 2)
            cv2.circle(resultado, (int(b['centro'][0]), int(b['centro'][1])), 4, (255, 0, 0), -1)

        # Las máscaras son de 1 canal (blanco y negro): las pasamos a 3 para poder juntarlas con el frame en color
        color = cv2.cvtColor(detector.color, cv2.COLOR_GRAY2BGR)
        movimiento = cv2.cvtColor(detector.movimiento, cv2.COLOR_GRAY2BGR)
        final = cv2.cvtColor(detector.mascara, cv2.COLOR_GRAY2BGR)

        # Juntamos las 4 en una cuadrícula 2x2: hstack pone una al lado de otra y vstack una encima de otra
        #   resultado | color
        #   MOG2      | final
        vista = np.vstack([np.hstack([resultado, color]), np.hstack([movimiento, final])])
        vista = cv2.resize(vista, None, fx=0.75, fy=0.75)   # 1280x960 no cabe en la pantalla: la hacemos más pequeña
        cv2.imshow('Deteccion', vista)

        tecla = cv2.waitKey(1) & 0xFF
        if tecla == ord('g'):
            # Guardamos la secuencia de transformación de la imagen, en orden
            cv2.imwrite(f'secuencia{n}_1_original.png', frame)
            cv2.imwrite(f'secuencia{n}_2_hsv.png', cv2.cvtColor(frame, cv2.COLOR_BGR2HSV))   # se ve con colores raros: es normal
            cv2.imwrite(f'secuencia{n}_3_color.png', detector.color)
            cv2.imwrite(f'secuencia{n}_4_mog2.png', detector.movimiento)
            cv2.imwrite(f'secuencia{n}_5_final.png', detector.mascara)
            cv2.imwrite(f'secuencia{n}_6_resultado.png', resultado)
            print(f'Guardada la secuencia {n}')
            n += 1
        elif tecla == ord('q'):
            break
    cam.cerrar()
    cv2.destroyAllWindows()
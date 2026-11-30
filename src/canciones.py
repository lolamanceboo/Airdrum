"""
Canciones del modo ritmo. Todas son música clásica o popular de DOMINIO PÚBLICO (de más de 100 años), en versión
"videojuego" (sintetizada con NumPy en ritmo.py).

Cada canción tiene:
    nombre, autor, bpm (tiempos por minuto) y repetir (cuántas veces suena todo)
    tiempos (opcional): tiempos por compás; 4 si no se pone (3 = vals, como el Cumpleaños feliz)
    timbre (opcional): 'suave' = melodía con senos (como un piano eléctrico) en vez de la onda cuadrada de 8 bits
    melodia, bajo: una cadena por compás, con notas 'NOTA:DURACIÓN'
        NOTA en notación inglesa (C = Do, D = Re, E = Mi, F = Fa, G = Sol, A = La, B = Si), '#' = sostenido,
        y el número es la octava (A4 = La de 440 Hz). '-' = silencio. DURACIÓN en tiempos (1 = negra, .5 = corchea)
    golpes: lo que hay que tocar, un compás por lista: (tiempo dentro del compás, instrumento)
"""

CANCIONES = [
    # 1) FÁCIL: un golpe cada 2 tiempos. Grieg, "En la gruta del rey de la montaña" (1875)
    {'nombre': 'El rey de la montana', 'autor': 'Grieg, 1875', 'bpm': 100, 'repetir': 2,
     'melodia': ['B4:.5 C#5:.5 D5:.5 E5:.5 F#5:.5 D5:.5 F#5:1',
                 'F5:.5 C#5:.5 F5:1 E5:.5 C5:.5 E5:1',
                 'B4:.5 C#5:.5 D5:.5 E5:.5 F#5:.5 D5:.5 F#5:.5 B5:.5',
                 'A5:.5 F#5:.5 D5:.5 F#5:.5 A5:2',
                 'B5:.5 C#6:.5 D6:.5 E6:.5 F#6:.5 D6:.5 F#6:1',
                 'F6:.5 C#6:.5 F6:1 E6:.5 C6:.5 E6:1',
                 'B5:.5 C#6:.5 D6:.5 E6:.5 F#6:.5 D6:.5 F#6:.5 B6:.5',
                 'A6:.5 F#6:.5 D6:.5 F#6:.5 B5:2'],
     'bajo':    ['B2:1 F#2:1 B2:1 F#2:1', 'C#3:1 G#2:1 C3:1 G2:1', 'B2:1 F#2:1 B2:1 F#2:1', 'D3:1 A2:1 F#2:2'] * 2,
     'golpes':  [[(0, 'Caja'), (2, 'Tom 1')], [(0, 'Tom 2'), (2, 'Caja')],
                 [(0, 'Caja'), (2, 'Tom 1')], [(0, 'Charles'), (2, 'Platillo')],
                 [(0, 'Tom 1'), (2, 'Tom 2')], [(0, 'Caja'), (2, 'Charles')],
                 [(0, 'Tom 1'), (2, 'Tom 2')], [(0, 'Caja'), (2, 'Platillo')]]},

    # 2) MEDIA: ritmo de rock (charles y caja) con toms. Korobeiniki, canción popular rusa (1861): la de Tetris
    {'nombre': 'Korobeiniki', 'autor': 'popular rusa, 1861', 'bpm': 100, 'repetir': 2,
     'melodia': ['E5:1 B4:.5 C5:.5 D5:1 C5:.5 B4:.5',
                 'A4:1 A4:.5 C5:.5 E5:1 D5:.5 C5:.5',
                 'B4:1.5 C5:.5 D5:1 E5:1',
                 'C5:1 A4:1 A4:1 -:1',
                 '-:.5 D5:1 F5:.5 A5:1 G5:.5 F5:.5',
                 'E5:1.5 C5:.5 E5:1 D5:.5 C5:.5',
                 'B4:1 B4:.5 C5:.5 D5:1 E5:1',
                 'C5:1 A4:1 A4:1 -:1'],
     'bajo':    ['E2:.5 E3:.5 E2:.5 E3:.5 E2:.5 E3:.5 E2:.5 E3:.5', 'A2:.5 A3:.5 A2:.5 A3:.5 A2:.5 A3:.5 A2:.5 A3:.5',
                 'G#2:.5 G#3:.5 G#2:.5 G#3:.5 E2:.5 E3:.5 E2:.5 E3:.5', 'A2:.5 A3:.5 A2:.5 A3:.5 A2:.5 A3:.5 A2:.5 A3:.5',
                 'D2:.5 D3:.5 D2:.5 D3:.5 D2:.5 D3:.5 D2:.5 D3:.5', 'C2:.5 C3:.5 C2:.5 C3:.5 C2:.5 C3:.5 C2:.5 C3:.5',
                 'B1:.5 B2:.5 B1:.5 B2:.5 E2:.5 E3:.5 E2:.5 E3:.5', 'A2:.5 A3:.5 A2:.5 A3:.5 A2:1 -:1'],
     'golpes':  [[(0, 'Charles'), (1, 'Caja'), (2, 'Charles'), (3, 'Caja')], [(0, 'Tom 1'), (2, 'Tom 2')],
                 [(0, 'Charles'), (1, 'Caja'), (2, 'Charles'), (3, 'Caja')], [(0, 'Tom 1'), (1, 'Tom 2'), (2, 'Platillo')],
                 [(0, 'Charles'), (1, 'Caja'), (2, 'Charles'), (3, 'Caja')], [(0, 'Tom 2'), (2, 'Tom 1')],
                 [(0, 'Charles'), (1, 'Caja'), (2, 'Tom 1'), (3, 'Tom 2')], [(0, 'Caja'), (2, 'Platillo')]]},

    # 3) DIFÍCIL: un golpe en cada tiempo y más rápido. Offenbach, "Galop infernal" o Can-Can (1858)
    {'nombre': 'Can-Can', 'autor': 'Offenbach, 1858', 'bpm': 120, 'repetir': 2,
     'melodia': ['G4:1 G4:1 A4:.5 C5:.5 B4:.5 A4:.5',
                 'D5:1 D5:1 D5:.5 E5:.5 B4:.5 C5:.5',
                 'A4:1 A4:1 A4:.5 C5:.5 B4:.5 A4:.5',
                 'G4:.5 G5:.5 F#5:.5 E5:.5 D5:.5 C5:.5 B4:.5 A4:.5',
                 'G4:1 G4:1 A4:.5 C5:.5 B4:.5 A4:.5',
                 'D5:1 D5:1 D5:.5 E5:.5 B4:.5 C5:.5',
                 'A4:1 A4:1 A4:.5 C5:.5 B4:.5 A4:.5',
                 'G4:.5 D5:.5 B4:.5 A4:.5 G4:2'],
     'bajo':    ['G2:1 D3:1 G2:1 D3:1', 'G2:1 D3:1 G2:1 D3:1', 'D2:1 A2:1 D2:1 A2:1', 'G2:1 D3:1 G2:1 D3:1',
                 'G2:1 D3:1 G2:1 D3:1', 'G2:1 D3:1 G2:1 D3:1', 'D2:1 A2:1 D2:1 A2:1', 'D2:1 A2:1 G2:2'],
     'golpes':  [[(0, 'Charles'), (1, 'Caja'), (2, 'Charles'), (3, 'Caja')], [(0, 'Tom 1'), (1, 'Tom 2'), (2, 'Tom 1'), (3, 'Tom 2')],
                 [(0, 'Charles'), (1, 'Caja'), (2, 'Charles'), (3, 'Caja')], [(0, 'Tom 1'), (1, 'Caja'), (2, 'Tom 2'), (3, 'Platillo')],
                 [(0, 'Charles'), (1, 'Caja'), (2, 'Charles'), (3, 'Caja')], [(0, 'Caja'), (1, 'Tom 1'), (2, 'Caja'), (3, 'Tom 2')],
                 [(0, 'Charles'), (1, 'Caja'), (2, 'Charles'), (3, 'Caja')], [(0, 'Tom 1'), (1, 'Tom 2'), (2, 'Platillo')]]},

    # 4) FÁCIL: Cumpleaños feliz (Hill, 1893). Es un VALS: compases de 3 tiempos ('tiempos': 3).
    #    Con timbre suave (sin la onda cuadrada de 8 bits, que en esta canción chirriaba) y una octava más grave.
    #    El primer compás es la anacrusa ("Cum-ple"): dos tiempos de silencio y entra la melodía
    {'nombre': 'Cumpleanos feliz', 'autor': 'Hill, 1893', 'bpm': 110, 'repetir': 2, 'tiempos': 3, 'timbre': 'suave',
     'melodia': ['-:2 G3:.75 G3:.25',
                 'A3:1 G3:1 C4:1',
                 'B3:2 G3:.75 G3:.25',
                 'A3:1 G3:1 D4:1',
                 'C4:2 G3:.75 G3:.25',
                 'G4:1 E4:1 C4:1',
                 'B3:1 A3:1 F4:.75 F4:.25',
                 'E4:1 C4:1 D4:1',
                 'C4:3'],
     'bajo':    ['-:3', 'C2:1 E3:1 G3:1', 'G2:1 B2:1 D3:1', 'G2:1 B2:1 D3:1', 'C2:1 E3:1 G3:1',
                 'C2:1 E3:1 A#3:1', 'F2:1 A2:1 C3:1', 'C2:1 E3:1 G2:1', 'C2:3'],
     'golpes':  [[], [(0, 'Caja'), (2, 'Charles')], [(0, 'Tom 1'), (2, 'Charles')],
                 [(0, 'Caja'), (2, 'Charles')], [(0, 'Tom 2'), (2, 'Charles')],
                 [(0, 'Caja'), (1, 'Tom 1'), (2, 'Tom 2')], [(0, 'Platillo'), (2, 'Charles')],
                 [(0, 'Caja'), (2, 'Tom 1')], [(0, 'Platillo')]]},
]

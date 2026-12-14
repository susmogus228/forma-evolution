"""FORMA sensor heads, joint encoder and local electronics. Dimensions in mm."""


def add_sensors_set():
    def dome(parent, frame, radius, height, material, name):
        # Ellipsoid turned about local Z. A single pole closes the highlight.
        steps, slices = 10, 48
        vertices = []
        faces = []
        for k in range(steps):
            a = k * pi / (2 * steps)
            r = radius * cos(a)
            for j in range(slices):
                u = 2 * pi * j / slices
                vertices.append((r * cos(u), r * sin(u), height * sin(a)))
        pole = len(vertices)
        vertices.append((0, 0, height))
        for k in range(steps):
            for j in range(slices):
                left = k * slices + j
                right = k * slices + (j + 1) % slices
                if k + 1 < steps:
                    faces.append((left, right, right + slices, left + slices))
                else:
                    faces.append((left, right, pole))
        faces.append(tuple(reversed(range(slices))))
        mesh(name, parent, frame, vertices, faces, material, side=range(len(faces) - 1))

    # Four independent pads share a floating force plate. The witness pin is
    # recessed so only the elastomer touches the ground at the nominal plane.
    p = begin('Pressure')
    cyl(p, T(z=19), 28, 16, dark, 1.5, 48, 34)
    box(p, T(z=31), (100, 94, 19), iv, 8, 'Load cell base')
    box(p, T(z=40), (101, 95, 7), orange, 3, 'Travel stop')
    cyl(p, T(z=47), 30, 11, black, 1)
    box(p, T(z=55), (104, 98, 11), steel, 4, 'Force plate')
    for x in (-1, 1):
        for y in (-1, 1):
            cyl(p, T(x * 34, y * 31, 47), 7, 12, steel, 1)
            f = T(x * 24, y * 22, 65)
            box(p, f, (43, 39, 11), rubber, 4, 'Pressure pad')
            for j in (-1, 0, 1):
                box(p, f @ T(0, j * 10, 5), (33, 6, 4), black, 1.5, 'Grip')
    cyl(p, T(z=63), 4.4, 6, orange)
    node('Force_Z', p, T(z=72))['sensor'] = 'pressure'

    # A narrow measuring drum sits between coaxial F60 seats. The pickup
    # brackets stay clear of both mating planes, including the index teeth.
    p = begin('Encoder')
    p['side_view'] = True
    p['length_mm'] = 86
    port(p, T(z=86))
    cyl(p, T(z=43), 27, 64, dark, 1)
    for z in (24, 62):
        cyl(p, T(z=z), 39, 16, iv, 2.7)
        cyl(p, T(z=z), 39.6, 4, steel, .7)
    cyl(p, T(z=43), 35, 23, black, 1)
    cyl(p, T(z=51), 36, 4, orange, .5)
    for j in range(36):
        long_tick = j % 3 == 0
        f = spin(10 * j) @ T(35, 0, 39 if long_tick else 37)
        box(p, f, (1.8, 2.4, 13 if long_tick else 7), iv if long_tick else alu, .4, 'Scale')
    for sign in (-1, 1):
        f = T(0, sign * 38, 43) @ rx(-90 * sign)
        box(p, f, (22, 44, 12), dark, 3, 'Inductive pickup')
        box(p, f @ T(z=6), (12, 20, 3), orange, 1)
        for j in (-1, 1):
            bolt(p, f @ T(0, j * 16, 6))
    node('Joint_readout', p, T(z=43))['sensor'] = 'encoder'

    # The suspended proof mass is visible through an open square carrier.
    p = begin('Accel')
    cyl(p, T(z=20), 28, 18, dark, 2)
    box(p, T(z=29), (92, 92, 15), dark, 6, 'Damper bed')
    box(p, T(z=37), (82, 82, 4), black, 1.6)
    for j in range(4):
        f = spin(90 * j)
        box(p, f @ T(41, 0, 46), (12, 79, 30), iv, 4, 'Carrier')
        cyl(p, f @ T(39, 39, 47), 8, 30, steel, 1)
        bolt(p, f @ T(39, 39, 62), 3)
        cyl(p, f @ T(28, 0, 52) @ tr(90), 4.5, 21, steel, .7)
        for side in (-1, 1):
            box(p, f @ T(27, side * 12, 52), (22, 3, 11), gold, .6, 'Leaf spring')
        box(p, f @ T(41, 0, 61), (7, 5, 2), orange, .5)
    box(p, T(z=52), (38, 38, 26), orange, 4, 'Proof mass')
    cyl(p, T(z=65), 10, 3, dark, .5, 8)
    for angle in (0, 90):
        box(p, spin(angle) @ T(z=66.5), (13, 2, 1), iv, .3, 'Datum')
    node('Linear_IMU', p, T(z=52))['sensor'] = 'acceleration'

    # A single recessed convex element sits inside a knurled focusing ring.
    p = begin('Camera')
    cyl(p, T(z=22), 28, 20, steel, 1, 48, 40)
    box(p, T(z=46), (107, 91, 46), iv, 12, 'Optical chassis')
    box(p, T(z=33), (108, 92, 8), orange, 3, 'Case seal')
    box(p, T(z=66), (105, 89, 15), dark, 7)
    for x in (-43, 43):
        for y in (-34, 34):
            bolt(p, T(x, y, 74), 2.7)
    cyl(p, T(z=80), 40, 16, steel, 1)
    cyl(p, T(z=90), 37, 15, black, 1)
    cyl(p, T(z=98), 43, 19, dark, 1)
    for j in range(32):
        box(p, spin(j * 11.25) @ T(43, 0, 98), (3, 4.5, 15), rubber, .9, 'Knurl')
    ring(p, T(z=108), 42, 32, 5, orange, .7)
    ring(p, T(z=112), 41, 31, 7, black, 1)
    ring(p, T(z=115), 35, 33, 2, steel, .3)
    dome(p, T(z=106), 30, 11, lens, 'Objective')
    ring(p, T(z=110), 29, 27.5, 1.5, light, .25)
    node('Optical_Z', p, T(z=117))['sensor'] = 'camera'

    # A cylindrical acoustic capsule hangs between two yoke arms.
    p = begin('Microphone')
    p['side_view'] = True
    cyl(p, T(z=22), 26, 20, dark, 1.5, 40, 20)
    box(p, T(z=34), (24, 102, 16), iv, 6, 'Cradle')
    for sign in (-1, 1):
        box(p, T(0, sign * 46, 67), (24, 11, 80), iv, 4, 'Yoke')
        f = T(0, sign * 42, 97) @ rx(-90 * sign)
        cyl(p, f, 11, 25, steel, 1)
        cyl(p, f @ T(z=12), 13, 7, orange, 1)
        bolt(p, f @ T(z=16), 4)
    cyl(p, T(z=92), 32, 76, black, 4)
    cyl(p, T(z=64), 34, 20, dark, 3)
    cyl(p, T(z=73), 35, 6, orange, 1)
    dome(p, T(z=128), 32, 21, rubber, 'Acoustic foam')
    for j in range(9):
        cyl(p, T(z=80 + j * 6), 34, 3, steel, .8, 48, name='Grille')
    for j in range(4):
        box(p, spin(j * 90) @ T(33, 0, 103), (5, 7, 57), alu, 1.3, 'Grille spine')
    for z, r in ((134, 33), (140, 29), (146, 20), (149, 10)):
        cyl(p, T(z=z), r, 3, steel, .8, 48, name='Crown')
    node('Acoustic_center', p, T(z=105))['sensor'] = 'microphone'

    # Insulated probe with a finned heat break and exposed contact bead.
    p = begin('Thermal')
    p['side_view'] = True
    cyl(p, T(z=26), 34, 28, iv, 3, 8)
    cyl(p, T(z=40), 32, 9, orange, 1)
    cyl(p, T(z=64), 18, 44, black, 1)
    for j in range(6):
        cyl(p, T(z=48 + j * 7), 36 - 2 * j, 3.6, steel, .8, 48, name='Heat sink')
    cyl(p, T(z=90), 19, 12, gold, 1, 6)
    cyl(p, T(z=104), 13, 19, iv, 1.5, 32, 9)
    cyl(p, T(z=138), 7.5, 55, steel, .7)
    cyl(p, T(z=164), 9, 11, gold, 1)
    dome(p, T(z=169), 9, 8, orange, 'Thermistor')
    node('Temperature_Z', p, T(z=177))['sensor'] = 'thermal'

    # Two offset sampling heads expose a left/right concentration gradient.
    p = begin('Resource')
    cyl(p, T(z=22), 28, 21, dark, 1.5)
    box(p, T(z=35), (73, 52, 23), iv, 8, 'Collector bridge')
    box(p, T(z=45), (69, 49, 8), orange, 3)
    for sign in (-1, 1):
        f = T(sign * 19, 0, 44) @ tr(sign * 23)
        cyl(p, f @ T(z=33), 11, 71, steel, 1)
        cyl(p, f @ T(z=16), 16, 28, dark, 2, 32, 13)
        cyl(p, f @ T(z=56), 13, 12, orange, 1)
        g = T(sign * 46, 0, 108)
        cyl(p, g, 15, 22, dark, 1.5, 48, 27)
        ring(p, g @ T(z=14), 27, 20, 10, iv, 1)
        ring(p, g @ T(z=16), 20, 17, 7, gold, .6)
        cyl(p, g @ T(z=11), 17, 4, black)
        for i in range(-2, 3):
            box(p, g @ T(i * 6, 0, 15), (2.4, 2 * sqrt(17 ** 2 - (i * 6) ** 2), 5), steel, .6, 'Intake')
        node('Sample_L' if sign < 0 else 'Sample_R', p, g @ T(z=20))['sensor'] = 'resource'

    # Recessed service display with a machined trace and three status lamps.
    p = begin('Monitor')
    cyl(p, T(z=21), 29, 19, dark, 1)
    box(p, T(z=39), (122, 84, 36), iv, 10, 'Diagnostic panel')
    box(p, T(z=48), (123, 85, 9), orange, 4)
    box(p, T(z=57), (119, 81, 16), dark, 6)
    box(p, T(-11, 0, 65), (87, 65, 5), steel, 2)
    box(p, T(-11, 0, 67), (81, 59, 4), lens, 1.8, 'Display')
    for y in (-18, 0, 18):
        box(p, T(-11, y, 69), (74, .7, .3), dark, .08, 'Grid')
    for x in (-39, -21, -3, 15):
        box(p, T(x, 0, 69), (.7, 52, .3), dark, .08, 'Grid')
    points = [(-45, 0), (-34, 0), (-27, 8), (-20, -6), (-12, 22),
              (-5, -18), (3, 4), (10, 0), (24, 0)]
    tube(p, [(x, y, 70) for x, y in points], 1.8, light, 'Diagnostic trace', 'POLY')
    for j, m in enumerate((orange, light, steel)):
        f = T(43, j * 18 - 18, 65)
        cyl(p, f, 7.5, 4, black, 1)
        cyl(p, f @ T(z=2), 4.8, 3, m, .7)
    node('Internal_bus', p, T(z=37))['sensor'] = 'monitor'

    # Three removable cartridges captured between a pair of side plates.
    p = begin('Memory')
    cyl(p, T(z=17), 29, 12, dark, 1)
    box(p, T(z=32), (111, 86, 24), dark, 5, 'Backplane')
    for x in (-51, 51):
        box(p, T(x, 0, 67), (13, 88, 87), iv, 5, 'Retention rail')
        for y in (-32, 32):
            bolt(p, T(x, y, 111), 2.6)
    for j in (-1, 0, 1):
        f = T(0, j * 26, 0)
        box(p, f @ T(z=71), (94, 21, 68), black, 3, 'Memory cartridge')
        box(p, f @ T(z=102), (87, 22, 12), steel, 2, 'Lock plate')
        box(p, f @ T(-5, 0, 108), (64, 16, 6), dark, 2, 'Pull recess')
        for x in (-32, 22):
            box(p, f @ T(x, 0, 114), (7, 8, 11), orange, 1.5, 'Pull tab')
        box(p, f @ T(-5, 0, 119), (61, 8, 5), orange, 2, 'Extraction handle')
        cyl(p, f @ T(34, 0, 108), 4.5, 3, black, .5)
        cyl(p, f @ T(34, 0, 110), 2.6, 2, light if j == 0 else gold, .4)


add_sensors_set()

"""Structural and mechanical parts for the FORMA component builder."""


def add_structure_set():
    def plate(parent, frame, outline, depth, material, bevel, name):
        count = len(outline)
        if sum(x * v - y * u for (x, y), (u, v) in
               zip(outline, outline[1:] + outline[:1])) < 0:
            outline = outline[::-1]
        vertices = [(x, y, z) for z in (-depth / 2, depth / 2) for x, y in outline]
        faces = [tuple(reversed(range(count))), tuple(range(count, count * 2))]
        for i in range(count):
            j = (i + 1) % count
            faces.append((i, j, j + count, i + count))
        return mesh(name, parent, frame, vertices, faces, material, bevel)

    def pivot(parent, name, frame, lo, hi, powered):
        a = node(name, parent, frame)
        a['joint'] = 'hinge_x'
        a['powered'] = powered
        a['min_deg'], a['max_deg'] = lo, hi
        a.lock_location = (True, True, True)
        a.lock_rotation = (False, True, True)
        stop = a.constraints.new('LIMIT_ROTATION')
        stop.owner_space = 'LOCAL'
        stop.use_limit_x = True
        stop.min_x, stop.max_x = radians(lo), radians(hi)
        return a

    def slide(parent, name, rest, stroke, kind):
        a = node(name, parent, T(z=rest))
        a['joint'] = kind
        a['min_mm'], a['max_mm'] = rest - stroke, rest + stroke
        a.lock_location = (True, True, False)
        a.lock_rotation = (True, True, True)
        stop = a.constraints.new('LIMIT_LOCATION')
        stop.owner_space = 'LOCAL'
        stop.use_min_z = stop.use_max_z = True
        stop.min_z, stop.max_z = (rest - stroke) * .001, (rest + stroke) * .001
        return a

    signs = (-1, 1)

    # Box truss with four chords, alternating shear webs and two end shoes.
    p = begin('Frame')
    p['length_mm'] = 216
    p['side_view'] = True
    for f in (I, T(z=216) @ rx(180)):
        cyl(p, f @ T(z=18), 28, 14, dark, 1, 48, 35)
        box(p, f @ T(z=26), (64, 94, 14), iv, 5, 'End shoe')
        box(p, f @ T(z=33), (58, 90, 5), orange, 1.8, 'Load spreader')
    for i in signs:
        for j in signs:
            box(p, T(22*i, 37*j, 108), (11, 12, 150), iv, 2.1, 'Chord')
            for z in (42, 108, 174):
                bolt(p, T(27.6*i, 37*j, z) @ tr(i*90), 2.5)
        for k in range(3):
            box(p, T(20*i, 0, 60 + 48*k) @ rx((-1)**k * 57),
                (8, 9, 86), dark, 1.4, 'Diagonal')
        box(p, T(0, 37*i, 108), (48, 11, 9), steel, 1.4, 'Cross tie')
    port(p, T(z=216))

    # Equipment deck with parallel T tracks and captive nuts.
    p = begin('Panel')
    cyl(p, T(z=19), 28, 16, dark, 1, 48, 38)
    deck = [(-89,-42), (-73,-58), (73,-58), (89,-42),
            (89,42), (73,58), (-73,58), (-89,42)]
    plate(p, T(z=28), deck, 9, dark, 3, 'Deck chassis')
    plate(p, T(z=34), deck, 5, orange, 1, 'Insulator')
    plate(p, T(z=39), deck, 8, iv, 2, 'Equipment deck')
    for i in signs:
        box(p, T(0, i*27, 43), (154, 17, 3), steel, 1, 'Extrusion')
        box(p, T(0, i*27, 44.3), (148, 8, 2), black, .6, 'T slot')
        for j in signs:
            box(p, T(j*52, i*27, 45.4), (16, 12, 2), alu, .6, 'Captive nut')
            cyl(p, T(j*52, i*27, 46.4), 3.6, 1, dark, .15, 16)
            bolt(p, T(j*75, i*43, 43), 2.4)
    box(p, T(z=43), (103, 6, 2), dark, .6, 'Datum')
    for k in range(-4, 5):
        box(p, T(11*k, 0, 44), (1.4, 5 if k % 2 == 0 else 3, .5), orange, .15)

    # Two sloped cheek plates meet at the ridge of a tapered shield.
    p = begin('Armor')
    cyl(p, T(z=26), 27, 28, dark, 2, 48, 46)
    spine = [(-9, -89), (9, -89), (13, 76), (7, 90), (-7, 90), (-13, 76)]
    plate(p, T(z=48), spine, 27, dark, 4, 'Keel')
    plate(p, T(z=60), [(x*.56, y*.96) for x,y in spine], 8, orange, 2, 'Ridge')
    for i in signs:
        f = T(7*i, 0, 54) @ tr(17*i)
        shape = [(i*x, y) for x,y in [(0,-93),(54,-64),(77,15),
                                        (77,64),(52,93),(0,93)]]
        plate(p, f @ T(z=-9), shape, 8, black, 3, 'Edge protector')
        plate(p, f, [(x*.955,y*.96) for x,y in shape], 14, iv, 4, 'Cheek')
        for x,y in ((16,-68),(43,-48),(62,53),(42,75),(16,75)):
            bolt(p, f @ T(i*x,y,7), 2.4)
        for k in range(3):
            box(p, f @ T(i*(25+13*k), 13, 7) @ spin(i*13),
                (6, 68-9*k, 4), steel if k != 2 else orange, 1.8, 'Wear strip')

    # The elastomer joint bends about the center of its recessed waist.
    p = begin('Flex')
    p['side_view'] = True
    a = pivot(p, 'Flex_X', T(z=72), -12, 12, False)
    a['limit_deg'] = 12.
    cyl(p, T(z=72) @ tr(90), 17, 37, rubber, 4)
    for part, f in ((p,I), (a,T(z=72) @ rx(180))):
        cyl(part, f @ T(z=22), 28, 20, iv, 2, 48, 34)
        cyl(part, f @ T(z=33), 34, 7, orange, 1)
        cyl(part, f @ T(z=50), 24, 32, rubber, 2, 48, 15)
        for k in range(3):
            cyl(part, f @ T(z=40 + 9*k), 32-3*k, 8, dark, 3, 48, 30-3*k)
    for i in signs:
        f = T(18*i,0,72) @ tr(i*90)
        cyl(p, f, 9, 6, steel, 1)
        cyl(p, f @ T(z=3), 6, 3, orange, .6, 6)
    port(a, T(z=72))

    # Fin stack on a fixed stator, separate continuous-turn output carrier.
    p = begin('Motor')
    p['side_view'] = True
    cyl(p, T(z=21), 28, 18, dark, 2, 48, 46)
    cyl(p, T(z=31), 47, 12, iv, 2)
    cyl(p, T(z=52), 39, 35, dark, 2)
    for k in range(20):
        box(p, spin(k*18) @ T(41,0,52), (9, 6, 33), steel, 1.6, 'Cooling fin')
    cyl(p, T(z=73), 47, 13, iv, 2)
    ring(p, T(z=78), 48, 42, 6, orange, 1)
    cyl(p, T(z=82), 39, 7, black, 1)
    a = node('Motor_Z', p, T(z=86))
    a['joint'], a['powered'] = 'continuous_z', True
    a.lock_location = (True, True, True)
    a.lock_rotation = (True, True, False)
    cyl(a, T(z=4), 42, 10, steel, 1, 48, name='Rotor')
    cyl(a, T(z=13), 35, 10, orange, 1, 48, 29)
    torx(a, T(z=9), 8, 38, 2)
    box(a, T(41,0,4), (3, 8, 8), orange, .7, 'Rotation index')
    port(a, T(z=30))

    # Side reservoir and metering bands distinguish the dashpot from a ram.
    p = begin('Damper')
    p['side_view'] = True
    cyl(p, T(z=67), 25, 109, dark, 2)
    cyl(p, T(z=66), 27, 78, iv, 2)
    for z in (34,98):
        box(p, T(0,26,z), (25, 49, 10), dark, 2, 'Reservoir clamp')
        cyl(p, T(0,44,z), 16, 11, steel, 1)
        bolt(p, T(13,28,z) @ tr(90), 2.7)
    cyl(p, T(0,44,66), 13, 90, orange, 2)
    cyl(p, T(0,44,113), 10, 7, dark, 1, 8)
    for z in (19,111):
        cyl(p, T(z=z), 28, 9, orange, 1)
    cyl(p, T(z=123), 22, 12, steel, 1, 8)
    cyl(p, T(z=130), 15, 7, black, 1)
    a = slide(p, 'Damper_Z', 192, 30, 'damper_z')
    cyl(a, T(z=-53), 11, 106, steel, 1)
    cyl(a, T(z=-4), 16, 15, rubber, 2)
    cyl(a, T(z=-1), 17, 12, dark, 1, 48, 27)
    port(a, T(z=16))

    # Swaged cable ferrules, offset jacket and a sliding upper cable terminal.
    p = begin('Tendon')
    p['side_view'] = True
    a = slide(p, 'Tendon_Z', 184, 14, 'tendon_z')
    for part, f in ((p,I), (a,T(z=16) @ rx(180))):
        cyl(part, f @ T(z=20), 27, 16, iv, 2, 48, 13)
        cyl(part, f @ T(z=30), 15, 9, orange, .9, 8)
        cyl(part, f @ T(z=37), 10, 10, dark, .9)
    path = [(0,0,40), (0,0,53), (0,-11,72), (0,-11,83), (0,0,104), (0,0,132)]
    tube(p, path, 10, rubber, 'Cable jacket')
    tube(p, [(9,y,z) for _,y,z in path], 2, orange, 'Jacket tracer')
    for z in (48,126):
        cyl(p, T(z=z), 12, 14, steel, 1)
        for dz in (-4,4):
            cyl(p, T(z=z+dz), 12.6, 2, dark, .4)
    cyl(a, T(z=-45), 4, 48, steel, .4)
    port(a, T(z=16))

    # Opposing hooked fingers with replaceable pads and double-shear supports.
    p = begin('Gripper')
    p['side_view'] = True
    cyl(p, T(z=22), 28, 20, dark, 1)
    box(p, T(z=33), (54, 109, 22), iv, 6, 'Palm')
    box(p, T(z=31), (56, 111, 9), orange, 3, 'Band')
    for i in signs:
        f = T(0,38*i,58)
        cyl(p, f @ tr(90), 12, 55, steel, .9)
        for j in signs:
            box(p, f @ T(20*j,0,-10), (10, 30, 32), dark, 3, 'Clevis')
            h = f @ tr(j*90)
            cyl(p, h @ T(z=21), 16, 12, dark, 1)
            cyl(p, h @ T(z=28), 12, 5, orange, 1)
            cyl(p, h @ T(z=31), 7, 3, steel, .5, 6)
        name = 'Jaw_Pos_X' if i > 0 else 'Jaw_Neg_X'
        a = pivot(p,name,f,*sorted((-10*i,14*i)),True)
        cyl(a, tr(90), 15, 28, steel, 1)
        profile = [(-11,3),(8,-4),(30,35),(30,73),(11,106),
                   (-7,106),(-7,77),(7,66),(7,39)]
        plate(a, axes(Y,Z,X), [(i*y,z) for y,z in profile], 26, iv, 3, 'Finger')
        box(a, T(0,-7*i,91), (29, 8, 31), rubber, 2, 'Grip pad')
        for k in range(4):
            box(a, T(0,-11*i,80+7*k), (27, 4, 3), black, .8, 'Grip rib')
        for j in signs:
            box(a, T(j*13,18*i,53), (3, 8, 33), orange, 1, 'Finger insert')

    # The wheel is rigidly keyed to its input. Drive it with a Motor upstream.
    p = begin('Wheel')
    p['radius_mm'] = 90
    p['center_mm'] = 48
    cyl(p, T(z=38), 26, 52, dark, 2)
    ring(p, T(z=48), 85, 65, 50, rubber, 5, 80)
    for k in range(28):
        for i in signs:
            box(p, spin(k*360/28) @ T(86,0,48+12*i) @ rx(i*15),
                (7.4, 11, 23), black, 1.9, 'Chevron tread')
    ring(p, T(z=48), 69, 58, 48, steel, 2, 64)
    ring(p, T(z=72), 69, 62, 6, orange, 1, 64)
    ring(p, T(z=72), 81, 77, 3, dark, .8, 80)
    for k in range(6):
        f = spin(60*k)
        box(p, f @ T(40,0,49) @ spin(18), (47, 16, 29), iv, 3, 'Spoke')
        box(p, f @ T(40,0,63) @ spin(18), (29, 7, 4), dark, 1, 'Spoke relief')
    cyl(p, T(z=64), 29, 12, steel, 2)
    torx(p, T(z=70), 6, 22, 2.6)
    cyl(p, T(z=71), 15, 8, dark, 1)
    cyl(p, T(z=76), 10, 6, orange, .8, 6)


add_structure_set()

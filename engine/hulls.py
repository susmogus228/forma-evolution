"""Contact and inertia proxies for the 44 FORMA modules.

The dimensions below are millimetres, like work/kit/make_modules.py and
extra_*.py. The public API emits metres in the unposed MODULE frame, even
for moving segments. The caller owns material, mass and contact policy.

These are simplified solids, not production CAD. Slots, tread gaps, coils,
cable bundles, electrical terminals and fin stacks use smooth envelopes.
Spring and rod sections overlap within their own joint like sliding sleeves.
"""
from math import cos, sin, radians, pi, sqrt


def _text(values):
    return ' '.join(f'{v:.12g}' for v in values)


def _geom(kind, pos, size, axis=2, degrees=0):
    result = {'type': kind, 'pos': _text(v / 1000 for v in pos),
              'size': _text(v / 1000 for v in size)}
    if degrees:
        a = radians(degrees) / 2
        q = [cos(a), 0., 0., 0.]
        q[axis + 1] = sin(a)
        result['quat'] = _text(q)
    return result


def _c(radius, bottom, top, x=0, y=0):
    return _geom('cylinder', (x, y, (bottom + top)/2), (radius, (top - bottom)/2))


def _b(width, depth, bottom, top, x=0, y=0):
    return _geom('box', (x, y, (bottom + top)/2), (width/2, depth/2, (top - bottom)/2))


def _catalog():
    # Each tuple is ordered by segment: fixed, first moving, second moving.
    parts = {}

    def rigid(name, *geoms):
        parts[name] = (geoms,)

    def terminal(name, shoulder, *geoms):
        rigid(name, _c(30, 0, shoulder), *geoms)

    signs = (-1, 1)
    core = [_b(263, 199, -75, 75)]
    for i in signs:
        core.extend([_geom('cylinder', (137.75*i, 0, 0), (30, 6.25), 1, 90),
                     _geom('cylinder', (0, 105.75*i, 0), (30, 6.25), 0, 90),
                     _c(30, 81*i-6, 81*i+6)])
    rigid('Core', *core)
    for length in (120, 180, 240):
        # Include the curved cable runs along both flanks.
        span = 68.8 if length == 120 else 70.6
        rigid(f'Beam{length}', _c(30, 0, 16), _b(56, span, 16, length-16),
              _c(30, length-16, length))

    fork = [_c(30, 0, 48), _geom('cylinder', (0, 0, 54), (33, 37.5), 0, 90)]
    for i in signs:
        # Fork seats are 132 mm along each branch from (0, 0, 47).
        for typ, mid, size in [('box', 59, (27.5, 29, 59)),
                               ('cylinder', 125, (30, 7))]:
            d = mid / sqrt(2)
            fork.append(_geom(typ, (i*d, 0, 47+d), size, 1, 45*i))
    rigid('Fork', *fork)
    for key in ('Hinge', 'Servo'):
        parts[key] = (
            (_c(30, 0, 22), _b(78, 45, 22, 53),
             _geom('cylinder', (0, 0, 81), (35, 48), 1, 90),
             _geom('cylinder', (0, 0, 81), (11, 55), 1, 90)),
            (_b(43, 38, 107, 148), _c(30, 148, 162)))
    parts['Slider'] = (
        (_c(30, 0, 30), _b(64, 58, 30, 124), _c(32, 124, 135)),
        (_c(15, 96, 172), _c(21, 172, 183), _c(30, 183, 197)))
    parts['Spring'] = (
        (_c(30, 0, 37), _c(32, 37, 47), _c(28.5, 47, 123)),
        (_c(28.5, 95, 154), _c(32, 154, 164), _c(30, 164, 186)))
    terminal('Contact', 43, _c(35, 43, 66))
    terminal('Range', 15, _b(105, 61, 15, 66), *[_c(21, 66, 82, 23*i) for i in signs])
    terminal('Gyro', 11, _c(41, 11, 49), _c(22, 49, 53))
    terminal('Compute', 20, _b(101.4, 80, 20, 115), _b(62, 54, 115, 119))
    terminal('Battery', 20, _b(118, 88, 20, 164), _b(44, 20, 164, 169))

    # The open truss and two opposing fingers retain their central voids.
    terminal('Frame', 19, _b(69, 94, 19, 35), _b(69, 94, 181, 197), _c(30, 197, 216),
             *[_b(12, 12, 35, 181, 22*i, 37*j) for i in signs for j in signs])
    terminal('Panel', 23.5, _b(178, 116, 23.5, 46.9))
    terminal('Armor', 35, _b(26, 185, 35, 64, y=.5),
             *[_geom('box', (40*i, .5, 41), (37, 92.5, 10), 1, i*17) for i in signs])
    parts['Flex'] = (
        (_c(30, 0, 14), _c(34, 14, 53), _c(26, 53, 72)),
        (_c(26, 72, 91), _c(34, 91, 130), _c(30, 130, 144)))
    parts['Motor'] = (
        (_c(30, 0, 21), _c(48, 21, 85)),
        (_c(42, 85, 96), _c(30, 96, 116)))
    parts['Damper'] = (
        (_c(30, 0, 116), _c(22, 116, 133.5), _c(16, 21, 116.5, y=44)),
        (_c(11, 103, 180), _c(17, 180, 194), _c(30, 194, 208)))
    parts['Tendon'] = (
        (_c(30, 0, 24), _c(15, 24, 54), _c(12, 54, 103, y=-10), _c(13, 103, 133)),
        (_c(4, 119, 158), _c(15, 158, 176), _c(30, 176, 200)))
    jaws = []
    for i in signs:  # negative Y first; the joint pivot is (0, +/-38, 58).
        jaws.append((_geom('box', (0, 46*i, 79), (13, 11, 23), 0, -27*i),
                     _b(26, 23, 96, 129, y=56.5*i),
                     _geom('box', (0, 49*i, 142), (13, 10, 20), 0, 30*i),
                     _b(29, 14, 134, 164.5, y=33*i)))
    parts['Gripper'] = (
        (_c(30, 0, 22), _b(56, 111, 22, 44),
         *[_geom('cylinder', (0, 38*i, 58), (16, 32.5), 1, 90) for i in signs]),
        *jaws)
    # The keyed hub has no free joint. The upstream Motor spins the whole wheel.
    terminal('Wheel', 23, _c(90, 23, 73), _c(29, 73, 79))

    terminal('Pressure', 21.5, _b(104, 98, 21.5, 60.5),
             *[_b(43, 39, 60.5, 72, 24*i, 22*j) for i in signs for j in signs])
    terminal('Encoder', 16, _c(39.6, 16, 70), _b(22, 91, 21, 65), _c(30, 70, 86))
    terminal('Accel', 21.5, _b(94, 94, 21.5, 63), _b(38, 38, 63, 67))
    terminal('Camera', 23, _b(108, 92, 23, 75), _c(44.5, 75, 117))
    terminal('Microphone', 26, _b(24, 103, 26, 42), _c(35.5, 54, 136),
             _c(25, 136, 150.5), *[_b(25, 19, 42, 110, y=49*i) for i in signs])
    terminal('Thermal', 12, _c(36, 12, 85), _c(19, 85, 114),
             _c(9, 114, 168), _geom('sphere', (0, 0, 168), (9,)))
    terminal('Resource', 23.5, _b(73, 52, 23.5, 49),
             *[_geom('cylinder', (32*i, 0, 73), (15, 30), 1, 23*i) for i in signs],
             *[_c(27, 97, 127.5, 46*i) for i in signs])
    terminal('Monitor', 21, _b(123, 85, 21, 65), _b(87, 65, 65, 71.8, -11))
    terminal('Memory', 20, _b(115, 88, 20, 112), _b(63, 60, 112, 121.5, -5))

    terminal('Solar', 33, _b(36, 116, 33, 54), _b(175, 113, 38.5, 49))
    terminal('Generator', 32, _c(79, 32, 69), _c(20, 69, 77))
    terminal('Regen', 22, _c(46.5, 22, 132), _c(30, 132, 154))
    terminal('Radiator', 32, _b(138, 108, 32, 90.5), _b(169, 69, 51, 81))
    terminal('Intake', 34, _c(57, 34, 58), _c(49, 58, 63.4))
    terminal('PowerLink', 32, _c(21, 32, 47), _c(21, 164, 179), _c(30, 179, 211),
             _b(33, 42, 47, 105.5, y=18.6), _b(33, 42, 105.5, 164, y=-18.6))
    terminal('Repair', 31, _b(64, 91, 31, 86), _c(16, 86, 132),
             *[_geom('box', (0, 37*i, 105), (10.5, 10, 36), 0, -13*i) for i in signs],
             *[_geom('box', (0, 34*i, 151), (10, 10, 22), 0, 37*i) for i in signs])
    petals = []
    for angle in range(0, 360, 60):
        a = radians(angle)
        petals.append(_geom('box', (65*cos(a), 65*sin(a), 88), (16.3, 17, 33.2), 2, angle))
    terminal('Nursery', 38, _c(63, 38, 67), *petals)
    terminal('Storage', 37, _c(62.1, 37, 139), _b(139.4, 16, 41, 139), _c(18, 139, 144))
    terminal('Recycler', 31, _b(122, 98, 31, 105), _b(142, 75, 65, 100),
             *[_b(144, 11, 105, 134.4, y=64.6*i) for i in signs],
             *[_b(11, 120, 105, 134.4, x=67.2*i) for i in signs])
    terminal('Radio', 38, _c(20, 38, 70), _c(77, 70, 99), _c(14, 99, 147))
    arms = []
    for angle in (30, 150, 270):
        a = radians(angle)
        arms.extend([_geom('box', (59*cos(a), 59*sin(a), 87), (19.2, 21.1, 34), 2, angle),
                     _geom('sphere', (65.65*cos(a), 65.65*sin(a), 104), (15,)),
                     _geom('box', (45*cos(a), 45*sin(a), 145), (19, 15, 25.7), 2, angle)])
    terminal('Builder', 37, _c(51, 37, 69), *arms)
    return parts


_PARTS = _catalog()


def shapes(kind: str, segment: int) -> list[dict]:
    """Return fresh MJCF attributes. Nonexistent segments have no geometry."""
    groups = _PARTS[kind]
    if not 0 <= segment < len(groups):
        return []
    return [geom.copy() for geom in groups[segment]]


def volume(shape: dict) -> float:
    """Individual proxy volume in m³ for distributing a prescribed module mass."""
    size = [float(x) for x in shape['size'].split()]
    if shape['type'] == 'box':
        return 8 * size[0] * size[1] * size[2]
    if shape['type'] == 'cylinder':
        return 2 * pi * size[0] ** 2 * size[1]
    if shape['type'] == 'sphere':
        return 4 * pi * size[0] ** 3 / 3
    raise ValueError(shape['type'])

"""Run with .venv/Scripts/python.exe -B engine/tests/hull_test.py."""
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import mujoco as mj
import numpy as np


ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
from hulls import shapes, volume


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


PARTS = load(ENGINE / 'logic' / 'parts.json')
PORTS = load(ENGINE / 'ports.json')['catalog']
BOUNDS = ENGINE / 'bounds.json'
SLIDE = {'Slider', 'Spring', 'Damper', 'Tendon'}
HINGE = {'Hinge': .081, 'Servo': .081, 'Motor': .086, 'Flex': .072, 'Gripper': .058}


def build(key):
    scene = ET.Element('mujoco')
    world = ET.SubElement(scene, 'worldbody')
    ET.SubElement(world, 'geom', type='plane', size='0 0 1')
    base = ET.SubElement(world, 'body', pos='0 0 0.4')
    ET.SubElement(base, 'freejoint')
    count = 3 if key == 'Gripper' else 2 if key in SLIDE or key in HINGE else 1
    groups = [shapes(key, i) for i in range(count)]
    assert all(groups) and not shapes(key, count), key
    total = sum(volume(q) for group in groups for q in group)
    for segment, group in enumerate(groups):
        body = base
        if segment:
            body = ET.SubElement(base, 'body')
            if key in SLIDE:
                ET.SubElement(body, 'joint', type='slide', axis='0 0 1',
                              limited='true', range='-0.01 0.01')
            else:
                y = (-.038 if segment == 1 else .038) if key == 'Gripper' else 0
                axis = '0 0 1' if key == 'Motor' else '1 0 0'
                ET.SubElement(body, 'joint', type='hinge', axis=axis, pos=f'0 {y} {HINGE[key]}')
        for attrs in group:
            assert set(attrs) <= {'type', 'pos', 'size', 'quat'}
            assert volume(attrs) > 0
            mass = PARTS[key]['mass'] * volume(attrs) / total
            ET.SubElement(body, 'geom', **attrs, mass=str(mass))
    model = mj.MjModel.from_xml_string(ET.tostring(scene, encoding='unicode'))
    data = mj.MjData(model)
    mj.mj_forward(model, data)
    assert data.ncon == 0, key
    assert np.isclose(model.body_mass.sum(), PARTS[key]['mass'], atol=1e-10)
    assert np.all(model.body_inertia[1:] > 0)
    assert np.all(np.isfinite(model.body_inertia))
    return model, data


def support(model, data, normal):
    """Exact support along a unit vector for a union of oriented primitives."""
    offsets = (data.geom_xpos[1:] - data.qpos[:3]) @ normal
    for i in range(1, model.ngeom):
        v = data.geom_xmat[i].reshape(3,3).T @ normal
        s = model.geom_size[i]
        if model.geom_type[i] == mj.mjtGeom.mjGEOM_CYLINDER:
            offsets[i-1] += s[0] * np.linalg.norm(v[:2]) + s[1] * abs(v[2])
        elif model.geom_type[i] == mj.mjtGeom.mjGEOM_BOX:
            offsets[i-1] += s @ abs(v)
        else:
            assert model.geom_type[i] == mj.mjtGeom.mjGEOM_SPHERE
            offsets[i-1] += s[0]
    return max(offsets)


def floor_test(key, model, data):
    if key == 'Wheel':
        data.qpos[3:7] = [2**-.5, 0, 2**-.5, 0]
        height = .09
    else:
        data.qpos[3:7] = [0, 1, 0, 0]
        height = {'Contact': .066, 'Pressure': .072}[key]
    for offset in (.00015, -.00015):
        data.qpos[2] = height + offset
        mj.mj_forward(model, data)
        assert (data.ncon > 0) == (offset < 0), (key, data.ncon, offset)
        if offset < 0:
            assert abs(min(c.dist for c in data.contact) - offset) < 1e-8
    print(f'{key}: first surface {height*1000:.2f} mm, {data.ncon} floor contacts')
    mj.mj_step(model, data, nstep=25)
    assert np.all(np.isfinite(data.qpos)) and data.time > .049


def main():
    assert len(PARTS) == 44 and set(PARTS) == set(PORTS)
    bounds = load(BOUNDS)
    assert set(bounds) == set(PARTS)
    errors = []
    edges = []
    segments = geoms = 0
    for key in PARTS:
        model, data = build(key)
        segments += model.nbody - 1
        geoms += model.ngeom - 1
        for slot in PORTS[key]:
            frame = np.asarray(slot['matrix_local_m'])
            normal = frame[:3,2] / np.linalg.norm(frame[:3,2])
            error = abs(support(model, data, normal) - frame[:3,3] @ normal)
            assert error < .0005, (slot['id'], error)
            errors.append(error)
        if bounds:
            assert len(bounds[key]) == model.nbody-1, key
            for side, sign in [('min', -1), ('max', 1)]:
                actual = np.max([sign*np.array(x[side]) for x in bounds[key]], axis=0)
                sim = [support(model,data,v) for v in sign*np.eye(3)]
                gap = np.abs(np.asarray(sim) - actual)
                edges.append((1000*max(gap),key,side))
                if max(gap) > .0005:
                    print(f'{key}.{side} error mm:', np.round((sim - actual)*1000, 3))
        if key == 'Gripper':
            for angle in np.arange(-10,15):
                data.qpos[7:] = np.deg2rad([-angle, angle])
                mj.mj_forward(model,data)
                assert data.ncon == 0, (key, angle)
        if key in {'Wheel','Contact','Pressure'}:
            floor_test(key, model, data)
        else:
            mj.mj_step(model, data, nstep=10)
            assert data.time > .019 and np.all(np.isfinite(data.qpos)), key
    if edges:
        print('Max visual AABB error mm:', max(edges))
        assert max(edges)[0] < .5
    print(f'MuJoCo {mj.__version__}: {len(PARTS)} modules, {segments} bodies, '
          f'{geoms} geoms, {len(errors)} planes, max error {1000*max(errors):.6f} mm')


if __name__ == '__main__':
    main()

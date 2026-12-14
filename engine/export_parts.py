"""Blender 5.3.1: blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P export_parts.py

Export the two saved FORMA catalogues, excluding studio geometry and poses from
example assemblies. Run from the engine directory or use an absolute script path.
"""
import base64
import gzip
import hashlib
import json
from pathlib import Path

import bpy
import numpy as np


ENGINE = Path(__file__).resolve().parent
KIT = ENGINE.parent / 'blender'
WORK = ENGINE / 'work'
WEB = ENGINE / 'web'
PALETTE = []


def read_array(items, field, width, dtype):
    data = np.empty(len(items) * width, dtype=dtype)
    items.foreach_get(field, data)
    return data.reshape(-1, width)


def material_index(material):
    # Store the actual linear RGB and Principled BSDF controls, not the studio's
    # baked appearance. Both libraries refer to the same set of finishes.
    shader = next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    inputs = shader.inputs
    color = list(inputs['Base Color'].default_value[:3])
    metal = inputs['Metallic'].default_value
    rough = inputs['Roughness'].default_value
    emission = np.array(inputs['Emission Color'].default_value[:3]) * inputs['Emission Strength'].default_value
    row = [round(x, 8) for x in [*color, metal, rough, *emission.tolist()]]
    if row not in PALETTE:
        PALETTE.append(row)
    return PALETTE.index(row)


def geometry(obj, depsgraph, inverse):
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        transform = inverse @ np.array(evaluated.matrix_world, dtype=float)
        linear = transform[:3, :3]
        points = read_array(mesh.vertices, 'co', 3, np.float32) @ linear.T + transform[:3, 3]
        corners = read_array(mesh.loops, 'vertex_index', 1, np.int32).ravel()
        triangles = read_array(mesh.loop_triangles, 'loops', 3, np.int32)
        if np.linalg.det(linear) < 0:
            triangles = triangles[:, ::-1]
        normals = read_array(mesh.corner_normals, 'vector', 3, np.float32) @ np.linalg.inv(linear)
        assert len(normals) == len(corners), obj.name
        lengths = np.linalg.norm(normals, axis=1)
        normals /= np.maximum(lengths[:, None], 1e-20)
        normals[lengths == 0] = (0.0, 0.0, 1.0)
        assert len(mesh.materials) == 1, obj.name
        finish = material_index(mesh.materials[0])
        return points[corners], normals, np.full(len(corners), finish, dtype=np.uint8), triangles.ravel()
    finally:
        evaluated.to_mesh_clear()


def sample_winding(root, joint):
    # Read the saved driver's endpoint transforms with Blender's simple
    # expression evaluator, never executing project scripts. Nothing is saved.
    coil = next(o for o in root.children if o.name.startswith('Spring winding'))
    assert all(d.driver.is_simple_expression for d in coil.animation_data.drivers)
    rest = joint.location.z
    limits = [joint['min_mm'] / 1000, joint['max_mm'] / 1000]
    samples = []
    try:
        for limit in limits:
            joint.location.z = limit
            bpy.context.view_layer.update()
            evaluated = coil.evaluated_get(bpy.context.evaluated_depsgraph_get())
            samples.append([round(limit - rest, 6), evaluated.scale.z, evaluated.location.z])
    finally:
        joint.location.z = rest
        bpy.context.view_layer.update()
    assert samples[0][0] < 0 < samples[1][0] and samples[0][1] < 1 < samples[1][1]
    return coil, samples


def segment(data, objects, graph, inverse, joint, spring=None):
    elements = [geometry(ob, graph, inverse) for ob in objects]
    positions, normals, finishes, triangles = zip(*elements)
    offsets = np.cumsum([0] + [len(p) for p in positions[:-1]])
    loops = np.concatenate([face + offset for face, offset in zip(triangles, offsets)])
    xyz = np.concatenate(positions)
    low, high = xyz.min(axis=0), xyz.max(axis=0)
    scale = (high - low) / 65535
    assert np.all(scale > 0) and np.all(np.isfinite(xyz))
    pivot = axis = None
    if joint is not None:
        local = inverse @ np.array(joint.evaluated_get(graph).matrix_world, dtype=float)
        pivot = local[:3, 3].round(7).tolist()
        vector = local[:3, 'xyz'.index(joint['joint'][-1])]
        axis = (vector / np.linalg.norm(vector)).round(7).tolist()
    bounds = dict(min=low.tolist(), max=high.tolist(), pivot=pivot, axis=axis)
    # Each vertex key includes material and split normal. Coincident seams and
    # hard bevels therefore survive welding. Keep vertices in source order for
    # the GPU cache and delta coding, independent of the internal sort order.
    q = np.rint((xyz - low) / scale).astype('<u2')
    n = np.rint(np.concatenate(normals) * 127).astype(np.int8)
    finish = np.concatenate(finishes)
    keys = np.column_stack((q.view(np.uint8), n.view(np.uint8), finish))
    if spring is not None:
        winding = np.concatenate([np.full(len(p), ob == spring[0], dtype=np.uint8)
                                  for ob, p in zip(objects, positions)])
        keys = np.column_stack((keys, winding))
    _, first, lut = np.unique(keys.view(f'V{keys.shape[1]}').ravel(), return_index=True, return_inverse=True)
    order = first.argsort()
    keep = first[order]
    indices = order.argsort()[lut.ravel()[loops]]
    count = len(keep)
    index_type = '<u2' if count < 65535 else '<u4'
    # Byte planes and adjacent differences compress repeated curved hardware.
    for field in q[keep].T:
        data.extend(np.diff(field, prepend=np.uint16(0)).astype('<u2').tobytes())
    data.extend(n[keep].T.tobytes())
    data.extend(finish[keep].tobytes())
    data.extend(np.diff(indices, prepend=0).astype(index_type).tobytes())
    err = np.linalg.norm(q * scale + low - xyz, axis=1).max()
    assert err < 0.000005
    metadata = [count, len(indices), low.tolist(), scale.tolist()]
    if spring is not None:
        run = np.flatnonzero(winding[keep])
        assert len(run) and len(run) == run[-1] - run[0] + 1
        metadata.append([int(run[0]), int(run[-1]) + 1, spring[1]])
    return bounds, metadata, float(err)


def export_library(file, sources):
    bpy.ops.wm.open_mainfile(filepath=str(file), load_ui=False, use_scripts=False)
    assert not bpy.context.preferences.filepaths.use_scripts_auto_execute
    for scene in bpy.data.scenes:
        if file.stem == 'modules' and 'Modules' not in scene.name:
            continue
        bpy.context.window.scene = scene
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        for root in scene.objects:
            if root.get('role') != 'module':
                continue
            key = root['type']
            assert key not in sources, key
            inv = np.linalg.inv(np.array(root.evaluated_get(graph).matrix_world, dtype=float))
            members = list(root.children_recursive)
            joints = sorted((o for o in members if o.get('joint')),
                            key=lambda o: (inv @ np.array(o.matrix_world))[1, 3])
            groups = {node: [] for node in [None, *joints]}
            for obj in members:
                if obj.type not in {'MESH', 'CURVE', 'FONT'}:
                    continue
                owner = obj.parent
                while owner != root and owner not in groups:
                    owner = owner.parent
                groups[None if owner == root else owner].append(obj)
            assert (len(joints) == 2 if key == 'Gripper' else len(joints) <= 1)
            spring = sample_winding(root, joints[0]) if key == 'Spring' else None
            raw = bytearray()
            pieces = [segment(raw, group, graph, inv, j, spring if j is None else None)
                      for j, group in groups.items()]
            sources[key] = raw, pieces, sum(map(len, groups.values()))
            print('EXPORTED', key, len(pieces), sum(o[1][1] for o in pieces) // 3, flush=True)


LOADER = r"""
// Generated by export_parts.py. Z up, metres, neutral coordinates at the module root.
window.loadFormaParts = async function loadFormaParts(THREE) {
    const metadata = __METADATA__;
    const palette = __PALETTE__;
    const encoded = '__DATA__';
    const compressed = Uint8Array.fromBase64 ? Uint8Array.fromBase64(encoded) :
        Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
    const stream = new Blob([compressed]).stream().pipeThrough(new DecompressionStream('gzip'));
    const buffer = await new Response(stream).arrayBuffer();
    const view = new DataView(buffer);
    let cursor = 0;
    // Standard Three.js palette textures preserve metal, rubber and light in
    // one ordinary MeshStandardMaterial without custom shaders or draw groups.
    const strength = Math.max(1, ...palette.flatMap(row => row.slice(5)));
    function texture(rgb) {
        const bytes = new Uint8Array(palette.length * 4);
        palette.forEach((row, i) => bytes.set([...rgb(row).map(x => Math.round(x * 255)), 255], i * 4));
        const t = new THREE.DataTexture(bytes, palette.length, 1);
        t.needsUpdate = true;
        return t;
    }
    const surface = texture(row => [0, row[4], row[3]]);
    const glow = texture(row => row.slice(5).map(x => x / strength));
    const material = new THREE.MeshStandardMaterial({
        vertexColors: true, metalness: 1, roughness: 1,
        metalnessMap: surface, roughnessMap: surface,
        emissive: 0xffffff, emissiveIntensity: strength, emissiveMap: glow
    });
    function build(key, ordinal, [count, size, min, step, winding]) {
        const positions = new Float32Array(count * 3);
        const normals = new Int8Array(count * 3);
        const colors = new Uint16Array(count * 3);
        const uv = new Uint16Array(count * 2);
        for (let d = 0; d < 3; d++) {
            let q = 0;
            for (let i = 0; i < count; i++, cursor += 2) {
                q = (q + view.getUint16(cursor, true)) & 65535;
                positions[3 * i + d] = min[d] + q * step[d];
            }
        }
        for (let d = 0; d < 3; d++)
            for (let i = 0; i < count; i++) normals[3 * i + d] = view.getInt8(cursor++);
        for (let i = 0; i < count; i++) {
            const id = view.getUint8(cursor++), rgb = palette[id];
            for (let d = 0; d < 3; d++) colors[3 * i + d] = Math.round(rgb[d] * 65535);
            uv[2 * i] = Math.round((id + 0.5) * 65535 / palette.length);
            uv[2 * i + 1] = 32768;
        }
        const small = count < 65535;
        const index = small ? new Uint16Array(size) : new Uint32Array(size);
        let last = 0;
        for (let i = 0; i < size; i++) {
            last = small ? (last + view.getUint16(cursor, true)) & 65535 :
                (last + view.getUint32(cursor, true)) >>> 0;
            cursor += small ? 2 : 4;
            if (last >= count) throw new Error('Invalid index for ' + key);
            index[i] = last;
        }
        const g = new THREE.BufferGeometry();
        g.setIndex(new THREE.BufferAttribute(index, 1));
        g.setAttribute('position', new THREE.BufferAttribute(positions, 3));
        g.setAttribute('normal', new THREE.BufferAttribute(normals, 3, true));
        g.setAttribute('color', new THREE.BufferAttribute(colors, 3, true));
        g.setAttribute('uv', new THREE.BufferAttribute(uv, 2, true));
        g.computeBoundingBox();
        g.computeBoundingSphere();
        if (winding) {
            // Only vertices of the coil deform. Keep the original neutral box
            // for assembly checks and make the culling sphere cover full travel.
            const [first, end, samples] = winding;
            g.morphTargetsRelative = true;
            g.morphAttributes.position = [];
            g.morphAttributes.normal = [];
            g.userData.springTravel = samples.map(sample => sample[0]);
            let padding = 0;
            for (const [, factor, shift] of samples) {
                const dp = new Float32Array(positions.length);
                const dn = new Float32Array(normals.length);
                for (let i = first * 3; i < end * 3; i += 3) {
                    dp[i+2] = positions[i+2] * (factor - 1) + shift;
                    padding = Math.max(padding, Math.abs(dp[i+2]));
                    // Inverse transpose of the non-uniform scale.
                    dn[i+2] = normals[i+2] / 127 * (1 / factor - 1);
                }
                g.morphAttributes.position.push(new THREE.BufferAttribute(dp, 3));
                g.morphAttributes.normal.push(new THREE.BufferAttribute(dn, 3));
            }
            g.boundingSphere.radius += padding;
        }
        const mesh = new THREE.Mesh(g, material);
        mesh.name = key + '/' + ordinal;
        return mesh;
    }
    const library = {};
    for (const [key, segments] of Object.entries(metadata))
        library[key] = segments.map((segment, i) => build(key, i, segment));
    if (cursor !== buffer.byteLength) throw new Error('Incomplete FORMA geometry');
    return library;
};

// Call after assigning both segment poses in their shared parent space.
// Each clone owns its weights while the immutable vertex buffers stay shared.
window.applyFormaSpring = function applyFormaSpring(base, rod) {
    const a = base.position, b = rod.position;
    const {x, y, z, w} = base.quaternion;
    // Dot displacement with the base's rotated local Z, including upside down.
    const travel = (b.x-a.x) * 2 * (x*z + w*y) + (b.y-a.y) * 2 * (y*z - w*x)
                 + (b.z-a.z) * (1 - 2 * (x*x + y*y));
    const [low, high] = base.geometry.userData.springTravel;
    base.morphTargetInfluences[0] = Math.max(0, travel / low);
    base.morphTargetInfluences[1] = Math.max(0, travel / high);
};
"""


def main():
    WEB.mkdir(exist_ok=True)
    WORK.mkdir(exist_ok=True)
    files = [KIT / 'modules.blend', KIT / 'extension.blend']
    keys = list(json.loads((ENGINE / 'logic' / 'parts.json').read_text(encoding='utf8')))
    fingerprints = {file.name: hashlib.sha256(file.read_bytes()).hexdigest() for file in files}
    sources = {}
    for file in files:
        export_library(file, sources)
    assert set(keys) == set(sources) and len(keys) == 44
    bounds = {key: [piece[0] for piece in sources[key][1]] for key in keys}
    metadata = {key: [piece[1] for piece in sources[key][1]] for key in keys}
    (WORK / 'export_bounds.json').write_text(json.dumps(bounds, indent=2), encoding='utf8')
    raw = b''.join(sources[key][0] for key in keys)
    packed = base64.b64encode(gzip.compress(raw, compresslevel=6, mtime=0)).decode('ascii')
    js = LOADER.replace('__METADATA__', json.dumps(metadata)).replace('__PALETTE__', json.dumps(PALETTE))
    js = js.replace('__DATA__', packed)
    (WEB / 'parts.js').write_text(js, encoding='utf8', newline='\n')
    for file in files:
        assert hashlib.sha256(file.read_bytes()).hexdigest() == fingerprints[file.name]
    report = dict(blender=bpy.app.version_string, sha256=fingerprints, modules=len(keys),
                  objects=sum(src[2] for src in sources.values()), segments=sum(map(len, metadata.values())),
                  triangles=sum(m[1] // 3 for group in metadata.values() for m in group),
                  vertices=sum(m[0] for group in metadata.values() for m in group),
                  finishes=len(PALETTE), bytes=len(js),
                  max_error_mm=1000 * max(o[2] for src in sources.values() for o in src[1]))
    (WORK / 'export_report.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print('EXPORT OK', report)


if __name__ == '__main__':
    main()

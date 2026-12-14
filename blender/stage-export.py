"""Read-only export from the editable FORMA maps. One atlas per route and a shared vista."""
import bpy, json, math, base64, gzip, struct
from pathlib import Path
out=Path(__file__).resolve().parent
a={}
for name in ['Flat','Slope','Ridges']:
    s=bpy.data.scenes[name+'_Concrete']
    bpy.context.window.scene=s
    dg=bpy.context.evaluated_depsgraph_get()
    labels=['STATION | '+name]
    if name=='Flat':labels.append('VISTA | Basalt coast')
    for item in labels:
        data=bytearray()
        for ob in bpy.data.collections[item].objects:
            if ob.type not in {'MESH','FONT'} or ob.name.startswith('Ocean'):continue
            ev=ob.evaluated_get(dg)
            m=ev.to_mesh()
            col=ev.active_material.diffuse_color
            color=[round(255*max(0,min(1,a))**(1/2.2)) for a in col[:3]]
            v=[struct.pack('<iiiBBBB',*[round(c*1e5) for c in (ev.matrix_world@p.co)],*color,255) for p in m.vertices]
            for tr in m.loop_triangles:
                for k in tr.vertices:data.extend(v[k])
            ev.to_mesh_clear()
        key='vista' if item.startswith('VISTA') else name.lower()
        a[key]=base64.b64encode(gzip.compress(data,compresslevel=4,mtime=0)).decode()
        print(key,len(data)//48,len(a[key]))
(out/'stage-world.json').write_text(json.dumps(a,separators=(',',':')),encoding="ascii")

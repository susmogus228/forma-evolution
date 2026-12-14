"""Create the editable desktop Blender kit. Run with Blender --background --factory-startup --python build_maps.py."""
import bpy as b
from mathutils import Vector as V, Matrix as M
from pathlib import Path
from math import sin, cos, tan, pi, sqrt
from random import Random
import sys
ROOT=Path(__file__).resolve().parent
assert 'cycles' in b.context.preferences.addons
b.ops.wm.read_factory_settings(use_empty=True)
D=b.data
base=b.context.scene
R=Random(108)
I=M.Identity(3)
Z=V((0,0,1))
PROFILES=['Flat','Slope','Ridges']
SURFACES=['Concrete','Rubber','Ice']
def rgb(h):
    return tuple((int(h[j:j+2],16)/255)**2.2 for j in (0,2,4))+(1,)
def mat(name,h,metal=0,rough=.54,emit=0):
    m=D.materials.new(name);m.diffuse_color=rgb(h)
    n=m.node_tree.nodes.get('Principled BSDF')
    n.inputs['Base Color'].default_value=rgb(h);n.inputs['Roughness'].default_value=rough
    n.inputs['Metallic'].default_value=metal
    if emit:
        n.inputs['Emission Color'].default_value=rgb(h);n.inputs['Emission Strength'].default_value=emit
    return m
def coat(label,base,low,high,scale,rough,detail,dist):
    m=mat(label,base,.04,rough)
    tree=m.node_tree;new=tree.nodes.new;wire=tree.links.new;P=tree.nodes['Principled BSDF']
    def shader(node,x,y):
        a=new('ShaderNode'+node);a.location=x,y;return a
    coords=shader('TexCoord',-1350,50)
    color=shader('TexNoise',-1000,380);wire(coords.outputs['Object'],color.inputs[0]);color.inputs['Scale'].default_value=scale
    color.inputs['Detail'].default_value=6
    ramp=shader('ValToRGB',-730,380);wire(color.outputs['Fac'],ramp.inputs[0]);ramp.color_ramp.elements[0].color=rgb(low)
    ramp.color_ramp.elements[1].color=rgb(high)
    ramp.color_ramp.elements[0].position=.20;ramp.color_ramp.elements[1].position=.77
    out=ramp.outputs[0]
    fine=shader('TexNoise',-1000,-120);wire(coords.outputs['Object'],fine.inputs[0]);fine.inputs['Scale'].default_value=detail
    fine.inputs['Detail'].default_value=3
    height=fine.outputs['Fac']
    if label=='Rubber':
        wave=shader('TexWave',-1000,-480);wave.bands_direction='Y';wave.inputs['Scale'].default_value=16
        wire(coords.outputs['Object'],wave.inputs[0])
        mix=shader('Math',-735,-170);mix.operation='ADD';wire(wave.outputs[0],mix.inputs[0]);wire(height,mix.inputs[1]);height=mix.outputs[0]
    if label=='Ice':
        v=shader('TexVoronoi',-710,-430);v.feature='DISTANCE_TO_EDGE';v.inputs['Scale'].default_value=1.24
        warp=shader('VectorMath',-1020,-580);warp.operation='SCALE';warp.inputs['Scale'].default_value=.105
        wire(color.outputs['Color'],warp.inputs[0]);ad=shader('VectorMath',-800,-720);ad.operation='ADD';wire(coords.outputs['Object'],ad.inputs[0]);wire(warp.outputs[0],ad.inputs[1]);wire(ad.outputs[0],v.inputs[0])
        rr=shader('ValToRGB',-460,-450);wire(v.outputs['Distance'],rr.inputs[0]);rr.color_ramp.elements[0].color=(.63,.63,.63,1);rr.color_ramp.elements[1].position=.008;rr.color_ramp.elements[1].color=(0,0,0,1)
        col=shader('MixRGB',-320,410);wire(rr.outputs[0],col.inputs[0]);wire(out,col.inputs[1]);col.inputs[2].default_value=rgb('D8F6FF');out=col.outputs[0]
        P.inputs['Coat Weight'].default_value=.11;P.inputs['Coat Roughness'].default_value=.24
    P.inputs['Specular IOR Level'].default_value=.20 if label=='Rubber' else .30
    wire(out,P.inputs['Base Color'])
    bump=shader('Bump',-225,-160);bump.inputs['Strength'].default_value=.39;bump.inputs['Distance'].default_value=dist
    wire(height,bump.inputs['Height']);wire(bump.outputs['Normal'],P.inputs['Normal'])
    return m
coats=[coat('Concrete','828D96','687179','A8B1B6',3,.82,240,.0019),coat('Rubber','313D46','19242C','364450',3,.77,330,.0055),coat('Ice','80BCD8','32688A','BBE3F0',1.8,.29,50,.0009)]
black=mat('Seals','0F1C24',.18,.40)
body=mat('Anodized graphite','263341',.43,.31)
panel=mat('Sidewalk panels','4A5966',.38,.43)
white=mat('Ivory paint','F6F3E8',.06,.35,.12)
orange=mat('Signal enamel','FF5811',.16,.28,.21)
metal=mat('Aluminium','A7B7BB',.84,.31)
glow=mat('Warm marker','FFEFD4',.02,.29,2.3)
sealine=mat('Expansion strips','26313F',.02,.64)
def collection(name):
    return D.collections.new(name)
def place(name,data,pt,rot=I):
    o=D.objects.new(name,data);o.location=V(pt);o.rotation_euler=rot.to_euler();group.objects.link(o)
    return o
def mesh(name,verts,faces,m,p=(0,0,0),rot=I,bevel=0):
    me=D.meshes.new(name);me.from_pydata(verts,[],faces);me.materials.append(m);me.update()
    o=place(name,me,p,rot)
    if bevel:
        mod=o.modifiers.new('Edge radius','BEVEL');mod.width=bevel;mod.segments=2;mod.harden_normals=True;mod.limit_method='ANGLE'
        o.modifiers.new('Panel normals','WEIGHTED_NORMAL')
    return o
def cube(pt,d):
    return [tuple(V(pt)+V((u*d[0]/2,v*d[1]/2,w*d[2]/2))) for w in (-1,1) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
faces0=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
def boxes(name,Q,m,bv=0):
    vs=[];fs=[]
    for pt,d in Q:
        n=len(vs);vs.extend(cube(pt,d));fs.extend([tuple(n+j for j in f) for f in faces0])
    return mesh(name,vs,fs,m,bevel=bv)
def box(name,p,d,m,bv=0,rot=I):
    return mesh(name,cube((0,0,0),d),faces0,m,p,rot,bv)
def label(s,p,size,m,rot=I):
    font=D.curves.new(s,'FONT');font.body=s;font.align_x='CENTER';font.align_y='CENTER';font.size=size;font.materials.append(m);font.resolution_u=4
    return place('Mark '+s,font,p,rot)
def pole(p,q,r1,r2,m):
    axis=V(q)-V(p);rot=axis.to_track_quat('Z','Y').to_matrix();n=14
    vs=[(r*cos(2*pi*j/n),r*sin(2*pi*j/n),h) for r,h in ((r1,0),(r2,axis.length)) for j in range(n)]
    fs=[tuple(range(n-1,-1,-1)),tuple(range(n,2*n))]+[(j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n)]
    return mesh('Tower',vs,fs,m,p,rot)
def look(o,q):
    o.rotation_euler=(V(q)-o.location).to_track_quat('-Z','Y').to_euler()
# One visual environment linked across all nine combinations.
group=scenery=collection('VISTA | Basalt coast')
sea=coat('Cold water','517187','3D6272','688D96',.25,.26,3,.055)
box('Ocean',(0,0,-2.05),(700,700,.1),sea)
for index,(depth,h,c) in enumerate([(64,3.36,'95AAB8'),(38,2.47,'788F9D'),(23,1.87,'526977'),(11,1.55,'344B58'),(6,.78,'263A45')]):
    rock=mat('Basalt '+str(index),c,.04,.82,0.28-index*.045)
    vs=[];fs=[]
    for n in range(241):
        x=(n-80)*depth/36
        s=x/depth
        amp=.97+.36*sin(5*s+depth)+.23*cos(12*s+depth)+.115*sin(39*s+depth)+R.uniform(-.055,.055)
        for k in range(6):
            y=depth*(.65+k*.072)+R.uniform(-.022,.022)*depth
            z=-2.12+(k/5)*(h*amp+1.68)+R.uniform(0,.052)*h
            vs.append((x+R.uniform(-.013,.013)*depth,y,z))
        if n:
            for k in range(5):
                j=n*6+k
                fs.extend([(j-6,j,j+1),(j-6,j+1,j-5)])
    mesh('Headland '+str(index),vs,fs,rock)
for x,y,height,angle in [(3.8,7.5,1.79,.27),(7.1,8,1.51,.8),(11.7,8.3,1.62,1.23)]:
    p=V((x,y,height));pole((x,y,-1.9),p,.064,.027,white);box('Nacelle',p,(.135,.18,.115),white,.042)
    hub=p+V((0,-.10,0))
    pole(hub,hub+V((0,-.083,0)),.062,.032,white)
    for i in range(3):
        a=i*pi*2/3+angle;blade=V((cos(a),0,sin(a)))
        pole(hub,hub+blade*.61,.03,.012,white)
        pole(hub+blade*.61,hub+blade*.68,.012,.009,orange)
group=lights=collection('RIG | Coast daylight')
world=D.worlds.new('Overcast sea');
nt=world.node_tree;ns=nt.nodes;LK=nt.links.new
bg=ns['Background'];bg.inputs[0].default_value=rgb('AEC7DD');bg.inputs[1].default_value=.84
view=ns.new('ShaderNodeTexCoord');view.location=(-1190,-60)
split=ns.new('ShaderNodeSeparateXYZ');split.location=(-980,-40);LK(view.outputs['Generated'],split.inputs[0])
mult=ns.new('ShaderNodeMath');mult.operation='MULTIPLY';mult.location=(-820,-40);mult.inputs[1].default_value=4.9;LK(split.outputs['Z'],mult.inputs[0])
sky=ns.new('ShaderNodeValToRGB');sky.location=(-670,-40);LK(mult.outputs[0],sky.inputs[0])
sky.color_ramp.elements[0].color=rgb('FFE9CC');sky.color_ramp.elements[1].color=rgb('76AED7')
middle=sky.color_ramp.elements.new(.60);middle.color=rgb('BBD6EB')
bright=ns.new('ShaderNodeBackground');bright.inputs[1].default_value=1.32;bright.location=(-390,-40)
LK(sky.outputs[0],bright.inputs[0]);lp=ns.new('ShaderNodeLightPath');lp.location=(-415,440)
mix=ns.new('ShaderNodeMixShader');mix.location=(18,228);bg.location=(-395,170);ns['World Output'].location=(335,229)
LK(lp.outputs[0],mix.inputs[0]);LK(bg.outputs[0],mix.inputs[1]);LK(bright.outputs[0],mix.inputs[2]);LK(mix.outputs[0],ns['World Output'].inputs[0])
def light(name,typ,p,target,power,col,sz):
    data=D.lights.new(name,typ);data.energy=power;data.color=rgb(col)[:3]
    if typ=='SUN':data.angle=sz
    else:data.shape='DISK';data.size=sz
    o=place(name,data,p);look(o,target)
light('Raking sun','SUN',(-3.2,4,3.5),(0,0,0),2.84,'FFD29A',.085)
light('Fill','AREA',(2,-2.4,4),(2,0,0),185,'DBEEFF',4)
light('Sky reflection','AREA',(4,3.9,3),(2,0,0),114,'DBF1FF',3)
# Position every measurement on global X, even where the deck pitches up.
def pl(x,y,z):return V((x,y,x*grade))+normal*z
def slab(name,x,y,z,w,d,h,m,bv=0):
    return box(name,pl(x,y,z),(w*stretch,d,h),m,bv,T)
def rail_batch(name,Q,m,bv=0):
    out=boxes(name,[(V((x*stretch,y,z)),(w*stretch,d,h)) for x,y,z,w,d,h in Q],m,bv)
    out.rotation_euler=T.to_euler();return out
def mark(text,x,y,z,f,m):
    return label(text,pl(x,y,z),f,m,T)
def decorate(ix):
    slab('Base frame',9.5,0,-.197,27,3.32,.263,body,.025)
    for x in [-3.1,.32,3.74,7.16,10.58,14,17.42,20.84]:
        h=2.14+x*grade
        box('Pier foot',(x,0,h/2-2.42),(.56,2.69,h),body,.065)
        slab('Pier head',x,0,-.404,.97,3.27,.16,panel,.026)
        slab('Pier gasket',x,0,-.500,.79,2.92,.041,black,.006)
        slab('Pier reflector',x,0,-.53,.72,2.9,.043,orange,.006)
    trims=[];grates=[];seg=[];rim=[];strip=[];studs=[]
    for side in [-1,1]:
        slab('Shoulder',9.5,side*1.291,-.042,27,.5,.082,body)
        slab('Corridor edge',9.5,side*1.0,.00038,27,.015,.0005,white)
        slab('Index stripe',9.5,side*1.324,.00042,27,.009,.0005,metal)
        slab('Index stripe',9.5,side*1.519,.00042,27,.011,.0005,orange)
        slab('Inset joint',9.5,side*1.542,-.014,27,.027,.03,black)
        for i in range(-4,23):
            x=i+.5
            trims.append((x,side*1.6,.014,.989,.115,.19))
            rim.append((x,side*1.54,.068,.91,.006,.012))
            strip.append((x+.33,side*1.536,.068,.19,.011,.017))
            seg.append((x,side*1.608,-.201,.99,.151,.108))
            for k in range(25):
                grates.append((i+.02+.04*k,side*1.425,.0003,.016,.112,.0017))
            for s in [-1,1]:
                studs.append((x+.44*s,side*1.6,.11,.017,.022,.004))
            if side==1 or i%4==0:
                if i%2==0 and not any(abs(i+.5-r)<.86 for r in [.82,9.82,17.82]):
                    for z,w,d,h,col in [(.19,.039,.053,.39,body),(.355,.046,.067,.105,orange),(.407,.047,.068,.022,glow),(.119,.078,.106,.053,black)]:
                        slab('Marker',i+.5,side*1.6,z,w,d,h,col,.004)
            if abs(i-3)<9:
                mark(str(i).zfill(2),i+.112,side*1.187,.0017,.103,white)
        for k in range(-39,230):
            length=.188 if k%10==0 else (.089 if k%5==0 else .046)
            lane=(k*.1,side*(1.068+length/2),.00072,.015 if k%10==0 else .005,length,.00062)
            (marksMajor if k%10==0 else marksMinor).append(lane)
    rail_batch('Sill',seg,panel,.004)
    rail_batch('Fasteners',studs,metal,.0012)
    rail_batch('Reflectors',strip,orange,.002)
    rail_batch('Trim',rim,metal,.001)
    rail_batch('Profiles',trims,body,.009)
    rail_batch('Drains',grates,black)
    rail_batch('Decimeters',marksMinor,white)
    rail_batch('Meters',marksMajor,orange)
    # Lane markings lie on the surface visually. They never become simulation colliders.
    for i in [-3,-2,-1,0,1,2,3,4,5,6,7,8,9,10,11,12]:
        if ix==2 and i>=2:continue
        slab('Expansion joint',i,0,.00012,.0025,2.07,.0002,sealine)
    slab('Origin',0,0,.00055,.017,2.05,.0002,white)
    for s in [-1,1]:
        slab('Gate',-.024,.84*s,.00044,.04,.292,.00025,orange)
        if ix != 2 or s > 0:
            mark('0'+str(ix+1),-.268,.762*s,.00087,.224,white)
            mark('F O R M A',-.272,.553*s,.00087,.055,white)
    # Elevation and distance markers are a visual reference only.
    arrow=[]
    for x in [.23,.43,.63]:
        for s in [-1,1]:
            box('Arrow',pl(x,.076*s,.0006),(.208,.03,.0005),white,.0001,T@M.Rotation(-s*pi/4,3,'Z'))
    if ix==2:
        for k in range(42):
            x=1.9+.48*k
            for s in (-1,1):
                slab('Ridge end cap',x,.927*s,.03528,.103,.095,.0005,orange,.0001)
                slab('Ridge edge line',x,1*s,.03530,.109,.015,.00052,white)
    f=M.Rotation(pi/2,3,'X')
    for x in [.82,9.82,17.82]:
        for sx in [-.41,.41]:
            slab('Sign post',x+sx,1.657,.279,.037,.038,.378,body,.003)
        slab('Distance board',x,1.643,.448,1.13,.055,.314,black,.012)
        slab('Route tag',x-.408,1.612,.448,.25,.01,.264,orange,.008)
        label('0'+str(ix+1),pl(x-.408,1.603,.445),.145,white,T@f)
        label(['FLAT','SLOPE','RIDGES'][ix],pl(x+.115,1.611,.487),.117,white,T@f)
        label(['0.00 %','+11.55 %','35 mm   /   480 mm'][ix],pl(x+.115,1.61,.385),.054,white,T@f)
        slab('Beacon',x+.484,1.611,.506,.021,.01,.066,glow,.002)
def scenecfg(s):
    s.unit_settings.system='METRIC';s.unit_settings.scale_length=1
    s.render.engine='CYCLES';s.cycles.samples=18;s.cycles.use_denoising=True;s.cycles.max_bounces=3
    s.render.resolution_x=1760;s.render.resolution_y=924;s.render.resolution_percentage=100
    s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast';s.view_settings.exposure=.14
    s.world=world;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
    s.render.filepath='//'+s.name+'.png'
def mount(s,*cc):
    for c in cc:s.collection.children.link(c)
for ix,tag in enumerate(PROFILES):
    alpha=.115 if ix==1 else 0
    grade=tan(alpha);stretch=1/cos(alpha)
    T=M.Rotation(-alpha,3,'Y');normal=T@Z
    group=rig=collection('STATION | '+tag)
    marksMajor=[];marksMinor=[]
    decorate(ix)
    viewpoint=[(-1.98,-4.87,1.49),(1.24,-5.20,1.22),(-1.90,-4.38,1.79)][ix]
    target=[(1.26,0,.58),(1.85,0,.49),(2.10,0,.68)][ix]
    camera=place(tag+' | Survey',D.cameras.new(tag),viewpoint);look(camera,target)
    camera.data.lens=[37,34,37][ix];camera.data.clip_start=.02;camera.data.clip_end=600
    anchor=place(tag+' | Origin',None,(0,0,0));anchor.empty_display_type='ARROWS';anchor.empty_display_size=.16
    anchor['direction']='+X';anchor['up']='+Z';anchor['width_m']=2.
    # Wire-only collision guides are shared by every coating. The engine can read the exact MJCF descriptors.
    group=guides=collection('GUIDES | '+tag)
    guides.hide_render=True;guides.hide_viewport=True
    gp=slab(tag+' | ground',9.5,0,-.003,27,8,.006,metal)
    gp['physics_name']='ground';gp['shape']='plane';gp['point']=[0.,0.,0.];gp['pitch_rad']=-alpha;gp.display_type='WIRE'
    if ix==2:
        ribmesh=None
        for j in range(42):
            x=1.90+j*.48
            if j==0:
                gh=box('ridge0',(x,0,0),(.11,8,.07),orange)
                ribmesh=gh.data
            else:
                gh=place('ridge'+str(j),ribmesh,(x,0,0))
            gh.display_type='WIRE';gh['physics_name']='ridge'+str(j);gh['shape']='box'
    shells=[]
    for k,material in enumerate(coats):
        labelID=tag+'_'+SURFACES[k]
        s=base if ix==k==0 else D.scenes.new(labelID)
        s.name=labelID;scenecfg(s)
        s['map']=tag;s['surface']=SURFACES[k];s['corridor_width_m']=2.;s['grade_radians']=alpha
        s['simulator']='No simulation. Inputs for a future surface lookup only.'
        group=collection('TOP | '+labelID)
        mount(s,group,rig,scenery,lights,guides);s.camera=camera
        if k==0:
            flat=slab(tag+' | Deck',9.5,0,-.035,27,2.08,.07,material)
            flat['role']='running_plane';flat['width_m']=2.;flat['slope_rad']=alpha
            shells.append(flat)
            if ix==2:
                # Profiles end at the visual shoulder. The analytic descriptors keep the original infinite plane and full obstacle width.
                first=None
                for j in range(42):
                    x=1.9+.48*j
                    if j==0:
                        rib=box('Rib 01',(x,0,0),(.11,2.08,.070),material)
                        first=rib
                    else:rib=place('Rib '+str(j+1).zfill(2),first.data,(x,0,0))
                    rib['role']='ridge';rib['index']=j;rib['physics_half_extent']=[.055,4,.035]
                    shells.append(rib)
        for original in shells:
            ob=original
            if k:
                ob=original.copy();ob.data=original.data;group.objects.link(ob)
            ob.name=labelID+' | '+('Deck' if ob['role']=='running_plane' else 'Rib '+str(ob['index']+1).zfill(2))
            ob.material_slots[0].link='OBJECT';ob.material_slots[0].material=material
            ob['surface']=SURFACES[k]
# Store a neutral camera view in the edit file. Viewport material colors are available without rendering.
b.context.window.scene=base
for screen in D.screens:
    for a in screen.areas:
        if a.type=='VIEW_3D':
            v=a.spaces.active;v.overlay.show_overlays=False;v.shading.color_type='MATERIAL';v.shading.light='STUDIO'
            v.region_3d.view_perspective='CAMERA';v.region_3d.view_camera_zoom=12;v.clip_end=650
b.context.preferences.filepaths.save_version=0
b.ops.wm.save_as_mainfile(filepath=str(ROOT/'maps.blend'),check_existing=False)
print('SAVED',len(D.scenes),len(D.objects))

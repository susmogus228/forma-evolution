"""Create FORMA technical assets. Native Blender. All dimensions in helpers are millimetres."""
import bpy as b, sys, math, json
from math import sin,cos,pi,radians,sqrt
from mathutils import Vector as V, Matrix as M
from pathlib import Path
D=Path(__file__).resolve().parent
P=b.context.preferences
b.ops.wm.read_factory_settings(use_empty=True)
P=b.context.preferences
P.filepaths.save_version=0
s=b.context.scene
s.name='01  |  Assembly'
gallery=b.data.scenes.new('02  |  Modules')
I=M.Identity(4)
X,Y,Z=[V(v) for v in ((1,0,0),(0,1,0),(0,0,1))]
def T(x=0,y=0,z=0):return M.Translation(V((x,y,z))*.001)
def R(a,k):return M.Rotation(radians(a),4,k)
def axes(x,y,z):return M([x,y,z]).transposed().to_4x4()
def spin(a):return R(a,'Z')
def tr(a):return R(a,'Y')
def rx(a):return R(a,'X')
def tint(h):
    a=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in a)+(1,)
def mat(n,h,met=.2,rough=.3,light=0):
    m=b.data.materials.new(n)
    m.diffuse_color=tint(h);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    for k,v in [('Base Color',tint(h)),('Metallic',met),('Roughness',rough),('Emission Color',tint(h)),('Emission Strength',light)]:p.inputs[k].default_value=v
    return m
iv=mat('01 / Porcelain enamel','EAE9E2',.29,.29)
dark=mat('02 / Graphite frame','2A333F',.64,.27)
black=mat('03 / Gasket','101821',.15,.44)
steel=mat('04 / Turned alloy','929FA8',.82,.2)
alu=mat('05 / Satin alloy','B5BEC4',.68,.32)
orange=mat('06 / Signal enamel','FF5811',.32,.27)
rubber=mat('07 / Soft pad','1A2026',.04,.62)
gold=mat('08 / Contact','EBA84D',.72,.24)
lens=mat('09 / Dark lens','072939',.58,.095)
light=mat('10 / Clear emitter','85F2FF',.2,.21,3.3)
floor=mat('Studio / Ceramic','CBD1D3',.03,.65)
line=mat('Studio / Index','949FA5',.19,.49)
ink=mat('Studio / Ink','20303C',.1,.58)
hot=mat('Studio / Copper','DE490C',.2,.48)
def col(scene,name):
    cl=b.data.collections.new(name)
    scene.collection.children.link(cl)
    return cl
def obj(name,d,pa=None,F=I):
    o=b.data.objects.new(name,d);C.objects.link(o)
    if pa:o.parent=pa
    o.matrix_basis=F
    return o
def node(n,pa=None,F=I):
    o=obj(n,None,pa,F);o.empty_display_type='PLAIN_AXES';o.empty_display_size=.009
    o.show_in_front=True
    return o
def mesh(n,pa,F,verts,faces,m,bv=0,side=None):
    d=b.data.meshes.new(n)
    d.from_pydata([V(v)*.001 for v in verts],[],faces);d.materials.append(m);d.update()
    ob=obj(n,d,pa,F)
    if side:
        for j in side:d.polygons[j].use_smooth=True
    if bv:
        md=ob.modifiers.new('Edges','BEVEL')
        md.width=bv*.001;md.segments=3 if bv>1 else 2;md.harden_normals=True;md.limit_method='ANGLE';md.angle_limit=.51
        w=ob.modifiers.new('Shading','WEIGHTED_NORMAL');w.keep_sharp=True
    return ob
def box(pa,F,d,m,bv=1,n='Case'):
    w,h,l=[x*.5 for x in d]
    v=[(a*w,q*h,j*l) for j in (-1,1) for a,q in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    return mesh(n,pa,F,v,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m,bv)
def cyl(pa,F,r,h,m,bv=.45,n=40,r2=None,name='Flange'):
    v=[(r0*cos(2*pi*i/n),r0*sin(2*pi*i/n),z) for z,r0 in [(-h/2,r),(h/2,r2 if r2!=None else r)] for i in range(n)]
    f=[tuple(reversed(range(n))),tuple(range(n,n*2))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    return mesh(name,pa,F,v,f,m,min(h*.4,bv),range(2,len(f)) if n>10 else None)
def ring(pa,F,r,ri,h,m,bv=.25,n=48):
    v=[(r0*cos(2*pi*i/n),r0*sin(2*pi*i/n),z) for r0,z in [(r,-h/2),(r,h/2),(ri,h/2),(ri,-h/2)] for i in range(n)]
    f=[(i+n*j,(i+1)%n+n*j,(i+1)%n+n*((j+1)%4),i+n*((j+1)%4)) for j in range(4) for i in range(n)]
    return mesh('Annulus',pa,F,v,f,m,bv,list(range(n))+list(range(2*n,3*n)))
def tube(pa,pts,r,m,name='Conduit',spline='BEZIER'):
    d=b.data.curves.new(name,'CURVE')
    d.dimensions='3D';d.bevel_depth=r*.001;d.bevel_resolution=3;d.resolution_u=12;d.use_fill_caps=True
    v=d.splines.new(spline)
    if spline=='BEZIER':
        v.bezier_points.add(len(pts)-1)
        for q,p in zip(v.bezier_points,pts):
            q.co=V(p)*.001;q.handle_left_type='AUTO';q.handle_right_type='AUTO'
    else:
        v.points.add(len(pts)-1)
        for q,p in zip(v.points,pts):q.co=tuple(V(p)*.001)+(1,)
    d.materials.append(m)
    return obj(name,d,pa)
def bolt(pa,F,r=2.3):
    cyl(pa,F,r,1.5,steel,.15,16,name='Fastener')
    cyl(pa,F@T(z=.79),r*.54,.21,black,.03,6,name='Hex')
def torx(pa,F,n,rad,r=2.1):
    for i in range(n):bolt(pa,F@spin((i+.5)*360/n)@T(rad),r)
def stamp(pa,F,txt,sz,m=ink,font=None):
    d=b.data.curves.new('Label','FONT')
    d.body=txt;d.align_x='CENTER';d.align_y='CENTER';d.size=sz*.001;d.extrude=.000055;d.resolution_u=4
    if font:d.font=font
    d.materials.append(m)
    return obj('Mark '+txt,d,pa,F)
# Each interface has an annular seating land. Inward depth 13 mm.
def port(pa,F,key='OUT'):
    port=node(root['type']+'.'+key,pa,F)
    port['role']='input' if key=='IN' else 'output'
    port['pattern']='F60';port['clock_step_deg']=90
    port['land_mm']=60.;port['axis']='+Z outward'
    port.empty_display_size=.014
    # Geometry follows the parent, while the empties remain available for mating.
    g=F
    cyl(pa,g@T(z=-10),29,8,dark,1)
    cyl(pa,g@T(z=-7.7),30,3.4,orange if key!='IN' else alu,.52)
    cyl(pa,g@T(z=-4.5),28,4,black)
    ring(pa,g@T(z=-1.5),30,23,3,steel,.29)
    cyl(pa,g@T(z=-2),22.98,4,black,.24)
    ring(pa,g@T(z=-.55),17.8,16.6,1.1,gold,.1)
    cyl(pa,g@T(z=-.8),10,1.6,dark,.08)
    for a in range(0,360,90):
        cyl(pa,g@spin(a)@T(12.6,0,-.7),1.85,1.4,gold,.13,14)
        cyl(pa,g@spin(a+45)@T(26.5,0,-.38),1.6,.76,black,.1,6)
        box(pa,g@spin(a)@T(28,0,-5.4),(3,4.8,3.1),orange,.35,'Index')
    return port
catalog={}
def begin(name,kind=True):
    global C,root
    C=col(gallery,'Part / '+name)
    root=node(name);root['type']=name
    root['role']='module';root['units']='m'
    catalog[name]=(root,C)
    if kind:port(root,rx(180),'IN')
    return root
def vent(pa,F,num=6,spacing=5,high=18):
    for k in range(num):
        box(pa,F@T((k-(num-1)*.5)*spacing,0,0),(spacing*.48,high,1.4),black,.54,'Louvre')
def core():
    p=begin('Core',False)
    box(p,I,(260,196,150),dark,23)
    box(p,T(z=4),(263,199,119),iv,18)
    box(p,T(z=-49),(262,198,11),orange,5)
    for sign in (1,-1):
        # The outward +Z of the flange sets the branch direction.
        fx=axes(Y*sign,Z,X*sign)
        fy=axes(X*sign,-Z,Y*sign)
        fz=I if sign==1 else rx(180)
        for dim,rot,dist in [('X',fx,144),('Y',fy,112),('Z',fz,87)]:
            k='OUT_'+('P' if sign==1 else 'N')+dim
            f=rot@T(z=dist)
            cyl(p,f@T(z=-14),41,7,black,1.7)
            cyl(p,f@T(z=-12),35,7,orange,1.6)
            torx(p,f@T(z=-10.65),8,37.9,1.55)
            port(p,f,k)
        for h in (-1,1):
            box(p,fy@T(h*80,-6,99.5),(67,64,4),iv,1.6)
            box(p,fy@T(h*80,14,102),(54,3,1.6),orange,.5)
            for j in (-1,1):
                for k in (-1,1):bolt(p,fy@T(h*80+26*j,-6+25*k,102),1.8)
            vent(p,fx@T(64*h,7,131.7),5,5,46)
            box(p,fz@T(80*h,0,75),(56,136,7),steel,3)
            box(p,fz@T(80*h,0,78.6),(50,127,5),dark,2)
            for j in range(12):box(p,fz@T(80*h,j*9.3-51,81),(44,3,2.5),black,.7)
        vent(p,fy@T(-80,-3,102),9,5,25)
        stamp(p,fy@T(80,-4,101.9)@rx(180)@tr(180),'F O R M A',9,dark)
        for j in (-1,1):
            box(p,fx@T(j*61,-34,132),(32,6,3),black,1)
            box(p,fx@T(j*61,-34,134),(22,2,1),light,.35)
    return p
def beam(length):
    p=begin('Beam'+str(length));p['length_mm']=length
    port(p,T(z=length))
    mid=length/2
    box(p,T(z=mid),(43,46,length-21),dark,8)
    box(p,T(z=mid),(53,51,length-42),iv,8)
    for e in (1,-1):
        d=I if e==1 else T(z=length)@rx(180)
        cyl(p,d@T(z=18),28,14,orange if e==1 else dark,2,40,26)
        for side in (-1,1):
            bolt(p,d@T(26.5,side*12,31)@tr(90),1.85)
    for i in (1,-1):
        f=tr(90*i)@T(0,0,26.6)
        box(p,T(i*26.5,0,mid),(2.5,9,length-66),steel,.9)
        box(p,T(i*28,0,mid),(1.6,5,length-72),black,.6)
        box(p,T(i*29,0,mid-7),(1,2.2,length-95),orange,.4)
        tube(p,[(0,i*24,15),(0,i*29,30),(0,i*29,length-30),(0,i*24,length-15)],2.7,black)
        tube(p,[(5,i*24,15),(5,i*29,30),(5,i*29,length-30),(5,i*24,length-15)],1.6,orange)
def fork():
    p=begin('Fork')
    cyl(p,T(z=35),27,50,dark,3)
    for sign in (1,-1):
        f=T(z=47)@tr(sign*45)
        box(p,f@T(z=63),(47,50,126),dark,9)
        box(p,f@T(z=68),(54,58,87),iv,9)
        box(p,f@T(z=107),(55,57,12),orange,3)
        for h in (-1,1):
            box(p,f@T(0,h*29,69),(11,2,58),steel,.6)
            for z in (40,97):bolt(p,f@T(0,h*30,z)@rx(-90*h),2.1)
        port(p,f@T(z=132),'OUT_'+('A' if sign==1 else 'B'))
    for side in (-1,1):
        F=T(0,side*27,54)@rx(-90*side)
        cyl(p,F,33,9,dark,2)
        cyl(p,F@T(z=5),26,4,orange,1)
        cyl(p,F@T(z=7),19,3,dark,.5)
        cyl(p,F@T(z=9),10,3,steel,.65,8)
        torx(p,F@T(z=4),6,29.5,1.7)

def joint(power):
    p=begin('Servo' if power else 'Hinge')
    body=orange if power else steel
    z=81
    cyl(p,T(z=21),27,21,dark,1)
    box(p,T(z=32),(76,45,20),dark,5)
    for side in [-1,1]:
        box(p,T(32*side,0,57),(14,44,63),iv,5)
        f=T(0,0,z)@tr(90*side)
        cyl(p,f@T(z=32),35,15,dark,2)
        cyl(p,f@T(z=41),32,8,body,1.4)
        cyl(p,f@T(z=45),28,5,black,1)
        cyl(p,f@T(z=48),23,4,steel,.8)
        ring(p,f@T(z=50),20,12,3,dark)
        cyl(p,f@T(z=51),11,5,black,.55,32)
        cyl(p,f@T(z=54),6.7,2,body,.35,6)
        torx(p,f@T(z=47.7),8,25.3,1.65)
        box(p,f@T(0,29,45),(4,5,2),iv,.38)
    cyl(p,T(z=z)@tr(90),29,49,black,2)
    cyl(p,T(z=z)@tr(90),17,67,steel,1)
    a=node('Axis_X',p,T(z=z));a['joint']='hinge_x';a['limit_deg']=75.;a['powered']=power
    a.lock_location=(True,True,True);a.lock_rotation=(False,True,True)
    stop=a.constraints.new('LIMIT_ROTATION');stop.owner_space='LOCAL';stop.use_limit_x=True;stop.min_x=radians(-75);stop.max_x=radians(75)
    box(a,T(z=37),(40,35,60),dark,5)
    box(a,T(z=51),(43,38,32),body,5)
    port(a,T(z=81))
def linear(spring):
    p=begin('Spring' if spring else 'Slider')
    cyl(p,T(z=26),27,28,black,1.7)
    cyl(p,T(z=28),29,13,orange,1)
    if spring:
        cyl(p,T(z=70),12,100,dark,1)
        cyl(p,T(z=120),10,110,steel,.9)
        cyl(p,T(z=42),32,10,steel,1)
        pts=[]
        for i in range(481):
            a=20*pi*i/480
            pts.append((24*cos(a),24*sin(a),49+103*i/480))
        coil=tube(p,pts,4.5,orange,'Spring winding','POLY')
        a=node('Slide_spring',p,T(z=168));a['joint']='spring_z'
        # Native drivers follow the end stop. They only contain arithmetic.
        for prop,expr in [('scale','(z-0.065)/0.103'),('location','0.049*(1-(z-0.065)/0.103)')]:
            d=coil.driver_add(prop,2).driver;v=d.variables.new();v.name='z';v.type='TRANSFORMS';t=v.targets[0];t.id=a;t.transform_type='LOC_Z';t.transform_space='LOCAL_SPACE';d.expression=expr
        cyl(a,T(z=-9),32,11,steel,1)
        cyl(a,T(z=1),28,15,black,.8)
        end=18;lo,hi=158,196
    else:
        box(p,T(z=78),(59,58,93),iv,8)
        for i in [-1,1]:
            for j in [-1,1]:
                cyl(p,T(i*24,j*24,78),3.5,107,dark,.7,18)
            box(p,T(i*30,0,80),(2,16,60),dark,.8)
            for k in range(6):box(p,T(i*31,0,59+k*8),(2,10 if k%2 else 6,2),orange,.3)
        cyl(p,T(z=124),32,10,dark,1.7)
        cyl(p,T(z=131),23,8,orange,.8)
        a=node('Slide_rod',p,T(z=186));a['joint']='slide_z'
        cyl(a,T(z=-55),15,109,steel,.9)
        cyl(a,T(z=-7),21,15,dark,2)
        end=11;lo,hi=152,224
    a['min_mm']=lo;a['max_mm']=hi
    a.lock_location=(True,True,False)
    lim=a.constraints.new('LIMIT_LOCATION');lim.use_min_z=True;lim.use_max_z=True
    lim.min_z=lo*.001;lim.max_z=hi*.001;lim.owner_space='LOCAL'
    port(a,T(z=end))
def contact():
    p=begin('Contact')
    cyl(p,T(z=24),26,27,dark,1,48,23)
    cyl(p,T(z=36),27,7,orange,.7)
    cyl(p,T(z=43),27,8,steel,.7,48,34)
    cyl(p,T(z=54),35,19,rubber,2.3)
    for i in range(12):
        box(p,spin(i*30)@T(25,0,63),(17,9,6),black,1.2,'Tread')
    cyl(p,T(z=63),17,6,rubber,.8)
    c=node('Sense_Z',p,T(z=66));c['sensor']='contact'
def rangefinder():
    p=begin('Range')
    cyl(p,T(z=16),28,14,dark,2)
    box(p,T(z=33),(104,60,36),iv,11)
    box(p,T(z=46),(105,61,13),orange,6)
    box(p,T(z=55),(99,56,22),black,9)
    for i in [-1,1]:
        f=T(i*23,0,67)
        cyl(p,f,21,13,dark,2)
        cyl(p,f@T(z=7),18,5,steel,.9)
        cyl(p,f@T(z=10),16,4,black,.6)
        cyl(p,f@T(z=12),12,4,lens,1)
        ring(p,f@T(z=14),10,9,1.2,light)
        cyl(p,f@T(z=14),6,1.8,light,.55)
    g=node('Ray_Z',p,T(z=83));g['sensor']='range'
def gyro():
    p=begin('Gyro')
    cyl(p,T(z=23),36,24,dark,2,48,40)
    cyl(p,T(z=33),41,9,orange,1.4)
    cyl(p,T(z=42),39,14,iv,2.4)
    ring(p,T(z=49),28,22,3,steel)
    cyl(p,T(z=49),21,6,dark,.7)
    ring(p,T(z=52),14,12,1.4,light)
    for i in range(4):box(p,spin(i*90)@T(16,0,52.5),(7,1.6,1),iv,.12)
    torx(p,T(z=49),8,33,1.85)
    node('IMU',p,T(z=34))['sensor']='angular_rate'
def compute(power):
    p=begin('Battery' if power else 'Compute')
    w,h,l=(108,80,134) if power else (96,77,85)
    cyl(p,T(z=18),29,15,dark,.9)
    box(p,T(z=l/2+20),(w,h,l),dark,9)
    box(p,T(z=l/2+18),(w+3,h+3,l-19),iv,8)
    box(p,T(z=l+12),(w+3,h+3,10),orange,3)
    box(p,T(z=l+22),(w-6,h-6,15),black,3)
    for i in [-1,1]:
        for j in [-1,1]:bolt(p,T(i*(w/2-11),j*(h/2-12),l+30),2.5)
        f=T(i*(w/2+2),0,l/2+19)@tr(90*i)
        if power:
            box(p,f,(79,28,2.6),black,1)
            for k in range(5):box(p,f@T(k*14-28,0,2),(9,16,2),steel,.4)
            for a in [-1,1]:
                box(p,T(0,i*(h/2+2),l/2+16)@T(a*26),(12,4,l-38),alu,1.4)
        else:
            vent(p,f,9,5.5,45)
    if power:
        box(p,T(z=l+31),(44,20,5),dark,1.5)
        box(p,T(z=l+34),(20,4,2),orange,.4)
    else:
        for j in range(11):box(p,T(j*5.6-28,0,l+31),(3,54,6),steel,.55)
C=None
core()
for l in (120,180,240):beam(l)
fork();joint(False);joint(True);linear(False);linear(True);contact();rangefinder();gyro();compute(False);compute(True)

def setup(sc,width,height):
    sc.render.engine='CYCLES'
    sc.render.resolution_x=width;sc.render.resolution_y=height;sc.render.resolution_percentage=100
    sc.cycles.samples=28;sc.cycles.max_bounces=5;sc.cycles.use_denoising=True
    sc.cycles.adaptive_threshold=.024
    sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
    sc.world=b.data.worlds.new('Soft studio');sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes['Background'];bg.inputs[0].default_value=tint('D1DDEA');bg.inputs[1].default_value=.47
    sc.unit_settings.system='METRIC';sc.unit_settings.length_unit='MILLIMETERS'
def aim(o,loc,target):
    o.location=loc;o.rotation_euler=(V(target)-V(loc)).to_track_quat('-Z','Y').to_euler()
def studio(sc,loc,target,scale=None,lens=56):
    global C
    C=col(sc,'Studio / '+sc.name[:2])
    cam=obj('Camera',b.data.cameras.new('Optics'))
    aim(cam,loc,target);sc.camera=cam
    cam.data.lens=lens;cam.data.clip_start=.003
    if scale:cam.data.type='ORTHO';cam.data.ortho_scale=scale
    for pos,power,size,co in [((-.72,-1.1,1.98),74,1.58,'FFF1DE'),((1.42,-.65,1.03),53,1.21,'D8EAFF'),((-.43,1.52,1.51),109,1.4,'E3EFFF')]:
        d=b.data.lights.new('Softbox','AREA');d.shape='DISK';d.size=size;d.energy=power;d.color=tint(co)[:3]
        light=obj('Light',d);aim(light,pos,(0,0,.12))
    box(None,T(z=-50),(18000,18000,100),floor,0,'Stage')
def coords(o):
    t=M.Identity(4)
    while o:
        t=o.matrix_basis@t;o=o.parent
    return t
def lowest(cl):
    return min((coords(ob)@v.co).z for ob in cl.objects if ob.type=='MESH' for v in ob.data.vertices)
def clone(key,id,accept=None,clock=0):
    global C
    base,src=catalog[key]
    C=col(s,'Build / '+id+' / '+key)
    refs={};heads={}
    for ob in src.objects:
        q=ob.copy();C.objects.link(q);q.name=id+' / '+ob.name;refs[ob]=q
        if ob.get('role')=='output':heads[ob.name.split('.')[-1]]=q
    for ob,q in refs.items():
        if ob.parent:q.parent=refs[ob.parent]
    a=refs[base];a['part_id']=id
    if accept:
        a.parent=accept;a.matrix_basis=spin(clock);a['clock']=clock
    return a,heads,refs
setup(s,2080,1400);setup(gallery,2480,1960)
A,H,_=clone('Core','00')
clone('Range','01',H['OUT_PX'])
clone('Battery','02',H['OUT_NX'],90)
clone('Gyro','03',H['OUT_PZ'])
for i,side in enumerate(('OUT_PY','OUT_NY')):
    forkA,F,_=clone('Fork',str(i+4).zfill(2),H[side])
    for j,k in enumerate(('OUT_A','OUT_B')):
        idx=6+i*6+j*3
        servo,D1,refs=clone('Servo',str(idx).zfill(2),F[k])
        pivot=next(v for v in refs.values() if v.get('joint'))
        pivot.rotation_euler.x=radians(-71)
        bar,D2,_=clone('Beam180',str(idx+1).zfill(2),D1['OUT'])
        pad,_,_=clone('Contact',str(idx+2).zfill(2),D2['OUT'])
b.context.view_layer.update()
dg=b.context.evaluated_depsgraph_get()
def bottom():
    heights=[]
    for ob in s.objects:
        if ob.type!='MESH':continue
        e=ob.evaluated_get(dg)
        heights.append(min((e.matrix_world@v.co).z for v in e.data.vertices))
    return min(heights)
A.location.z=-bottom()
b.context.view_layer.update()
s['scope']='Connector test with linked geometry. Manually posed. No gait or simulation data.'
studio(s,(1.47,-1.96,1.065),(0,0,.246),None,64)
for side in [-1,1]:
    box(None,T(0,side*755,.06),(5800,3,.11),line,0,'Reference stripe')
    for j in range(-21,22):
        major=j%5==0
        box(None,T(50*j,side*708,.1),(3 if major else 1,46 if major else 17,.16),hot if major else line,0,'Ruler')
    box(None,T(0,side*782,.07),(720,6,.12),hot,0)
# A catalogue is laid out in true scale. Port axes and hierarchies are local to each asset.
studio(gallery,(0,-2.3,5.8),(0,.008,.025),1.66)
font_path=Path('C:/Windows/Fonts/calibrib.ttf')
f=b.data.fonts.load(str(font_path)) if font_path.exists() else b.data.fonts[0]
names=['ЯДРО','БАЛКА','РАЗВИЛКА','ШАРНИР','ПОВОРОТНЫЙ ПРИВОД','ЛИНЕЙНЫЙ ПРИВОД','ПРУЖИНА','ДАТЧИК КОНТАКТА','ДАЛЬНОМЕР','ГИРОСКОП','ВЫЧИСЛИТЕЛЬ','АККУМУЛЯТОР']
keys=['Core','Beam180','Fork','Hinge','Servo','Slider','Spring','Contact','Range','Gyro','Compute','Battery']
for i,key in enumerate(keys):
    x=(i%4-1.5)*394;y=(1-i//4)*423
    for sub,a in enumerate([key] if i!=1 else ['Beam120','Beam180','Beam240']):
        o,cl=catalog[a]
        if i in (0,2):basis=spin(-20) if not i else spin(-22)@rx(-90)
        elif i in (7,8,9):basis=spin(-29)@rx(-36)
        else:basis=spin(-68)@rx(-90)@spin(90)
        o.matrix_basis=basis
        pts=[coords(ob)@v.co for ob in cl.objects if ob.type=='MESH' for v in ob.data.vertices]
        center=[500*(min(p[k] for p in pts)+max(p[k] for p in pts)) for k in range(2)]
        side=(sub-1)*84 if i==1 else 0
        o.matrix_basis=T(x-center[0]-side*.374,y+16-center[1]+side*.927,-1000*min(p.z for p in pts))@basis
    stamp(None,T(x-155,y-164,.3),str(i+1).zfill(2),30,hot,f)
    label=stamp(None,T(x-125,y-164,.3),names[i],25,ink,f)
    label.data.align_x='LEFT'
    box(None,T(x,y-189,.08),(344,1.55,.12),line,0)
    box(None,T(x-159,y-189,.24),(26,2.8,.2),hot,0)
# Convert labels into editable, font-independent meshes on the catalogue floor.
b.context.window.scene=gallery
b.context.view_layer.update()
deps=b.context.evaluated_depsgraph_get()
for o in list(C.objects):
    if o.type=='FONT':
        me=b.data.meshes.new_from_object(o.evaluated_get(deps),depsgraph=deps)
        new=obj(o.name+'.type',me,None,o.matrix_basis)
        b.data.objects.remove(o,do_unlink=True)
if font_path.exists():b.data.fonts.remove(f)
b.context.window.scene=s
b.context.view_layer.update()
# Frame the saved example in the editable viewport.
for screen in b.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            v=area.spaces.active;v.region_3d.view_perspective='CAMERA'
            v.overlay.show_overlays=False;v.shading.color_type='MATERIAL';v.shading.light='STUDIO'
            v.shading.show_cavity=True;v.shading.cavity_type='WORLD';v.clip_start=.001
s.render.filepath='//assembly.png';gallery.render.filepath='//modules.png'
b.ops.wm.save_as_mainfile(filepath=str(D/'modules.blend'))
print('KIT',len(catalog),'ASSETS',len(b.data.objects),'OBJECTS',A.location.z,'HEIGHT')

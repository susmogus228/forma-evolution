"""Blender socket frames -> MuJoCo multibody tree. World Z up, metres."""
import xml.etree.ElementTree as ET
from math import sin,cos,pi
from functools import lru_cache
import numpy as np
import mujoco as mj
import hulls
from growth import HOME,PORTS,PARTS,DRIVEN,SENSE,json,segment_count

BOUNDS=json.loads((HOME/'bounds.json').read_text())
SURF={'concrete':.92,'rubber':1.48,'ice':.055}
TREAD_ICE=.18
TREAD_ROLL=.0012  # Rolling torque limit = normal force times this length (m).
MAPS=['flat','ridges','slope']
DT=.0025
def vec(a):return ' '.join(f'{x:.11g}' for x in a)
def quat(mat):
    q=np.zeros(4);mj.mju_mat2Quat(q,mat.flatten());return q
def attachment(parts,p):
    i=p['parent']; kind=parts[i]['kind']; o=PORTS[kind][p['slot']]
    assert o['id'].split('.')[-1]==p['port']
    a=p['roll']*pi/180
    M=np.array(o['matrix_local_m'])
    M[:3,:3]=M[:3,:3]@np.array([[cos(a),-sin(a),0],[sin(a),cos(a),0],[0,0,1]])
    return M
def driven(parts,p):
    i=p['parent']
    while parts[i]['kind'] in ('Encoder','Regen'):i=parts[i]['parent']
    return parts[i]['kind']=='Motor'
def joint(body,act,k,i,s,b):
    lin=k in ('Slider','Spring','Damper','Tendon')
    attr=dict(name=f'j{i}_{s}',type='slide' if lin else 'hinge',axis=vec(b['axis']),pos=vec(b['pivot']),
              damping='.035',armature='.002' if lin else '.00035')
    limits={'Slider':'-.034 .038','Spring':'-.010 .028','Damper':'-.03 .03','Tendon':'-.014 .014',
            'Flex':'-.20944 .20944','Hinge':'-1.309 1.309','Servo':'-1.309 1.309',
            'Gripper':'-.174533 .244346' if s==1 else '-.244346 .174533'}
    if k in limits:attr.update(range=limits[k])
    if k=='Motor':attr.update(damping='.007')
    if k=='Slider':attr.update(damping='3')
    if k=='Spring':attr.update(stiffness='800',damping='6')
    if k=='Damper':attr.update(damping='12')
    if k=='Tendon':attr.update(stiffness='900',damping='5')
    if k=='Flex':attr.update(stiffness='2',damping='.11')
    ET.SubElement(body,'joint',**attr)
    if k not in DRIVEN:return
    kp,kv,effort={'Motor':(0,.4,1.7),'Servo':(16,1.1,4),'Slider':(850,18,60),'Gripper':(3,.15,.8)}[k]
    params=dict(name=f'a{i}_{s}',joint=attr['name'],kv=str(kv),forcerange=f'{-effort} {effort}')
    if kp:params['kp']=str(kp)
    ET.SubElement(act,'position' if kp else 'velocity',**params)
@lru_cache(None)
def hull(k):
    row=[hulls.shapes(k,j) for j in range(segment_count(k))]
    total=sum(hulls.volume(z) for items in row for z in items)
    return [[dict(z,mass=str(hulls.volume(z)/total*PARTS[k]['mass'])) for z in items] for items in row]
def make_xml(parts,terrain,surface,stock,tread=False):
    pitch=.115 if terrain=='slope' else 0
    root=ET.Element('mujoco',model='Forma')
    ET.SubElement(root,'compiler',angle='radian',autolimits='true')
    ET.SubElement(root,'option',timestep=str(DT),iterations='15',integrator='implicitfast',cone='elliptic',tolerance='1e-8')
    world=ET.SubElement(root,'worldbody')
    floor=dict(priority='2',friction=f'{SURF[surface]} .002 .00012',group='0',solref='.006 1',contype='2',conaffinity='1')
    ET.SubElement(world,'geom',type='plane',euler=f'0 {-pitch} 0',size='25 1.04 .04',**floor)
    if terrain=='ridges':
        for j in range(42):ET.SubElement(world,'geom',type='box',pos=f'{1.9+.48*j} 0 0',size='.055 1.04 .035',**floor)
    act=ET.SubElement(root,'actuator')
    tips=[];tires=[]
    for i,p in enumerate(parts):
        k=p['kind']; assert p['count']==len(BOUNDS[k])
        if not i:
            base=ET.SubElement(world,'body',name='m0_0')
            ET.SubElement(base,'freejoint',name='root')
            if stock>1.e-9:
                ET.SubElement(base,'geom',type='sphere',size='.048',mass=str(stock),group='5',contype='0',conaffinity='0',rgba='0 0 0 0')
        else:
            A=attachment(parts,p)
            base=ET.SubElement(tips[p['parent']],'body',name=f'm{i}_0',pos=vec(A[:3,3]),quat=vec(quat(A[:3,:3])))
            if k=='Wheel' and not driven(parts,p):
                ET.SubElement(base,'joint',name=f'j{i}_0',type='hinge',axis='0 0 1',pos='0 0 .048',damping='.004',armature='.00015')
        for s,items in enumerate(hull(k)):
            body=base
            if s:
                body=ET.SubElement(base,'body',name=f'm{i}_{s}')
                joint(body,act,k,i,s,BOUNDS[k][s])
            for shape in items:
                ET.SubElement(body,'geom',**shape,group='1',solref='.006 1',conaffinity='3',rgba='.88 .59 .28 1' if s else '.68 .71 .73 1')
        if tread and k=='Wheel':
            # Only the outer cylinder is rubber. Keep hub and body contacts unchanged.
            tire=max(base.findall('geom'),key=lambda g:float(g.get('size').split()[0]))
            tire.set('name',f'tire{i}')
            tires.append(tire.get('name'))
        tips.append(body)
    if tires:
        # Explicit pairs override the high-priority ground only at the tread.
        contact=ET.SubElement(root,'contact')
        mu=TREAD_ICE if surface=='ice' else SURF[surface]
        friction=f'{mu} {mu} .002 {TREAD_ROLL} {TREAD_ROLL}'
        for j,ground in enumerate(world.findall('geom')):
            ground.set('name',f'ground{j}')
            for tire in tires:
                ET.SubElement(contact,'pair',geom1=ground.get('name'),geom2=tire,
                              condim='6',friction=friction,solref='.006 1')
    return ET.tostring(root,encoding='unicode')

class Rig:
    def __init__(self,parts,terrain,surface,stock,tread=False):
        self.parts=parts;self.env=terrain,surface;self.stock=stock
        self.tread=bool(tread)
        self.xml=make_xml(parts,terrain,surface,stock,tread=self.tread)
        m=self.m=mj.MjModel.from_xml_string(self.xml)
        d=self.d=mj.MjData(m)
        self.ids=np.array([m.body(f'm{i}_{s}').id for i,p in enumerate(parts) for s in range(p['count'])])
        self.which=np.array([-1]+[int(m.body(i).name[1:].split('_')[0]) for i in range(1,m.nbody)])[m.geom_bodyid]
        self.sensors=[(i,p['kind'],m.body(f'm{i}_0').id) for i,p in enumerate(parts) if p['kind'] in SENSE]
        self.channels=[]
        for j in range(m.nu):
            i,s=map(int,m.actuator(j).name[1:].split('_'));a=i;loss=1
            while parts[a]['parent']>0:
                a=parts[a]['parent']
                if parts[a]['kind']=='PowerLink':loss/=.95
            self.channels.append((i,s,parts[i]['kind'],loss))
        self.losses=np.array([z[-1] for z in self.channels])
        self.idle=sum(PARTS[p['kind']]['idle'] for p in parts)
        if self.tread:self.idle+=.08*sum(p['kind']=='Wheel' for p in parts)
        self.command=sum(PARTS[p['kind']]['action'] for p in parts if p['kind'] in DRIVEN)
        pitch=.115 if terrain=='slope' else 0
        d.qpos[3:7]=[cos(pitch/2),0,-sin(pitch/2),0]
        mj.mj_forward(m,d)
        normal=np.array([-sin(pitch),0,cos(pitch)])
        # Lowest support in the plane normal; do not drop from a fixed spawn height.
        low=0
        for j in np.where(m.geom_group==1)[0]:
            v=normal@d.geom_xmat[j].reshape(3,3)
            r=m.geom_size[j];t=m.geom_type[j]
            if t==mj.mjtGeom.mjGEOM_BOX:radius=abs(v)@r
            elif t==mj.mjtGeom.mjGEOM_CYLINDER:radius=r[0]*np.linalg.norm(v[:2])+r[1]*abs(v[2])
            elif t==mj.mjtGeom.mjGEOM_SPHERE:radius=r[0]
            else:raise ValueError(t)
            low=min(low,d.geom_xpos[j]@normal-radius)
        d.qpos[2]=(.00002-low)/normal[2];mj.mj_forward(m,d)
        self.initial=d.qpos.copy()
    def pose(self):
        return np.column_stack((self.d.xpos[self.ids],self.d.xquat[self.ids])).round(7).ravel().tolist()
    def collision(self,only=None):
        # Include welded pairs that are filtered out of the dynamics solver.
        m,d=self.m,self.d
        g=np.where(m.geom_group==1)[0]
        left=g if only is None else g[self.which[g]==only]
        delta=d.geom_xpos[left,None,:]-d.geom_xpos[g]
        radius=m.geom_rbound[left,None]+m.geom_rbound[g]
        mask=(self.which[left,None]>self.which[g])&(np.sum(delta**2,axis=2)<radius**2)
        for a,b in zip(*np.where(mask)):
            j,h=left[a],g[b]
            if mj.mj_geomDistance(m,d,j,h,.001,None)<-.00005:
                return (int(self.which[j]),int(self.which[h]))
        for z in d.contact:
            a,b=self.which[z.geom]
            if min(a,b)<0 and (only is None or max(a,b)==only) and z.dist<-.00005:return (int(max(a,b)),-1)
        return None
    def transplant(self,old):
        m,d=self.m,self.d
        for j in range(old.m.njnt):
            name=old.m.joint(j).name
            d.joint(name).qpos[:]=old.d.joint(name).qpos
            d.joint(name).qvel[:]=old.d.joint(name).qvel
        d.time=old.d.time
        mj.mj_forward(m,d)
        if self.collision(len(self.parts)-1):return None
        def mechanical(r):
            M=np.empty((r.m.nv,r.m.nv));mj.mj_fullM(r.m,r.d,M)
            return M,M@r.d.qvel,9.81*(r.m.body_mass@r.d.xipos[:,2])
        _,po,uo=mechanical(old);M,p,u=mechanical(self)
        # Conserve spatial momentum about the unchanged free joint.
        d.qvel[:6]+=np.linalg.solve(M[:6,:6],po[:6]-p[:6])
        mj.mj_forward(m,d)
        _,pn,un=mechanical(self)
        assert np.max(abs(pn[:6]-po[:6]))<1e-7
        assert abs(m.body_mass.sum()-old.m.body_mass.sum())<1e-7
        assert np.max(abs(d.xpos[self.ids[:len(old.ids)]]-old.d.xpos[old.ids]))<1e-7
        return max(0,un-uo+.5*(pn@d.qvel-po@old.d.qvel))

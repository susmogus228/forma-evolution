"""A genome encodes attachment preferences and a shared motor policy, never a saved body."""
from pathlib import Path
from math import pi, sin
import json, random
from logic.rules import Creature, PARTS, Denied

HOME=Path(__file__).resolve().parent
PORTS={k:sorted([p for p in v if p['kind']=='output'],key=lambda p:p['id']) for k,v in json.loads((HOME/'ports.json').read_text())['catalog'].items()}
for k,v in PORTS.items():
    assert len(v)==PARTS[k]['outputs']
NAMES=list(PARTS)[1:]
MOVING=('Hinge','Servo','Slider','Spring','Flex','Damper','Tendon','Motor','Gripper')
DRIVEN=('Motor','Servo','Slider','Gripper')
BASE=[k for k in NAMES if PARTS[k]['base']]
LOAD=('Frame','Beam120','Beam180','Beam240','Fork','Flex')
ACTIVE=('Servo','Slider','Motor','Hinge','Spring')
SENSE=('Gyro','Range','Contact','Pressure','Accel','Encoder','Monitor')
# Proposal weights are explicit search biases, not a requirement to install any component.
def proposals(parent,extended):
    ids=NAMES if extended else BASE
    pool=list(ids)
    for name in ids:
        if name in LOAD:pool.extend([name]*2)
        if name in ACTIVE:pool.extend([name]*4)
        if name in DRIVEN and name!='Gripper':pool.extend([name]*5)
        if name in ('Contact','Wheel'):pool.extend([name]*3)
        if parent=='Motor' and name=='Wheel':pool.extend([name]*36)
        if parent=='Servo' and name in LOAD:pool.extend([name]*4)
        if parent in LOAD and name in ACTIVE:pool.extend([name]*3)
    return pool
POOLS={(k,e):proposals(k,e) for k in PARTS for e in (True,False)}
def seed_genome(r):
    return dict(seed=r.getrandbits(30), taste=[r.gauss(0,.62) for _ in NAMES],
        affinity=[r.gauss(0,.41) for _ in range(16)],
        orient=[r.gauss(0,.47) for _ in range(4)],
        lateral=r.uniform(-.2,.86), longitudinal=r.uniform(-.17,.32), symmetry=r.uniform(.1,1.2),
        deep=r.uniform(-.25,.38), threshold=r.uniform(.24,.97), thrift=r.uniform(.4,1.7),
        pace=r.uniform(.5,2.7), amplitude=r.uniform(.12,1.1), phase=r.uniform(0,6.283),
        steering=r.uniform(-1,1), sync=r.uniform(-1,1), drive=r.uniform(-16,16),
        feedback=r.uniform(-.5,.5), growth=r.uniform(-.75,.75), variation=r.uniform(.01,.76))
def clamp(x,a,b):return max(a,min(x,b))
def mutate(g,r):
    import copy
    h=copy.deepcopy(g)
    op=r.choice(['taste','taste','affinity','orient','seed','deep','lateral','longitudinal','threshold','symmetry','thrift','growth','pace','drive','drive','phase','feedback','variation','amplitude','steering','sync'])
    if isinstance(h[op],list):
        i=r.randrange(len(h[op]))
        h[op][i]=clamp(h[op][i]+r.gauss(0,.59),-2,2)
        return h,f'{op}[{i}]'
    if op=='seed':
        h[op]=r.getrandbits(30)
    else:
        sd,lo,hi={'drive':(4,-16,16),'phase':(.7,0,2*pi),'threshold':(.36,-1,3),'amplitude':(.22,.03,1.25),
            'pace':(.34,.22,3.25),'thrift':(.32,.08,3),'variation':(.24,0,1.4)}.get(op,(.27,-1.5,1.5))
        h[op]=clamp(h[op]+r.gauss(0,sd),lo,hi)
    return h,op
def family(k):
    return 0 if k=='Core' else 1 if k in LOAD else 2 if k in MOVING else 3
def segment_count(kind):
    return 3 if kind=='Gripper' else 2 if kind in MOVING else 1
def describe(c):
    a=[]
    for key,n in c.nodes.items():
        k=n['kind']; p=n['parent'];pr=int(p) if p and p!='core' else (0 if p else -1)
        port=PORTS[c.nodes[p]['kind']][n['port']]['id'].split('.')[-1] if p else ''
        a.append(dict(kind=k,parent=pr,port=port,slot=n['port'],roll=n.get('roll',0),count=segment_count(k)))
    return a
def choices(c,g,tick,signals=None):
    """Sample local proposals from open sockets. The outside map and score are intentionally absent."""
    sockets=[]
    for key,n in c.nodes.items():
        depth=len(list(c.path(key)))
        if depth>6:continue
        for out in c.free(key):
            sockets.append((key,n['kind'],out,depth))
    if not sockets or len(c.nodes)>24:return []
    rng=random.Random(g['seed']+tick*104729)
    proposals=[]
    late=signals is not None
    seen=set()
    for j in range(8+8*c.amount('Compute')):
        key,parent,out,depth=rng.choice(sockets)
        socket=PORTS[parent][out]['id'].split('.')[-1]
        pool=POOLS[(parent,c.expanded)]
        kind=rng.choice(pool)
        # A mirror proposal is optional. It competes with independent samples.
        mirror=None
        if parent=='Core':
            for n in list(c.nodes.values())[1:]:
                if n['parent']=='core' and (out-n['port'])%6==3:mirror=n
        if mirror and rng.random()<clamp(g['symmetry']*.63,0,.83):kind=mirror['kind']
        if kind=='Encoder' and (parent not in MOVING or parent=='Gripper'):continue
        if kind=='Regen' and parent not in ('Servo','Motor','Slider'):continue
        cfg=PARTS[kind]
        cost=cfg['build']+(4 if kind=='Wheel' and g.get('tread') else 0)
        if cost>c.energy or cfg['material']>c.material:continue
        rot=rng.randrange(4)
        if (key,out,kind,rot) in seen:continue
        seen.add((key,out,kind,rot))
        score=g['taste'][NAMES.index(kind)]+g['affinity'][4*family(parent)+family(kind)]+g['orient'][rot]*.45
        if parent=='Core':
            if socket.endswith('Y'):score+=g['lateral']
            if socket.endswith('X'):score+=g['longitudinal']
        if mirror and mirror['kind']==kind:score+=g['symmetry']
        if kind in ('Wheel','Contact'):score+=.28
        if parent=='Motor' and kind=='Wheel':score+=.7
        if kind in DRIVEN:score+=.37
        score+=g['deep']*(depth-1)*.6+rng.gauss(0,.23)
        score-=g['thrift']*(.028*cost+.4*cfg['material']/max(1,c.material)+.105*(len(c.nodes)-1))
        score-=g['threshold']-.77
        if late:
            score+=g['growth']+.5*signals.get('strain',0)*g['feedback']-.1*abs(signals.get('gyro',0))
        proposals.append(dict(parent=key,slot=out,port=socket,kind=kind,roll=rot*90,score=round(score,6),
                              cost=cost,material=cfg['material']))
    return sorted(proposals,key=lambda a:-a['score'])
def install(c,a):
    extra=a.get('cost',PARTS[a['kind']]['build'])-PARTS[a['kind']]['build']
    if extra not in (0,4) or (extra and a['kind']!='Wheel'):raise Denied('attachment tariff')
    if c.energy<PARTS[a['kind']]['build']+extra:raise Denied('budget')
    key=c.add(a['parent'],a['slot'],a['kind'],a['roll'])
    if extra:c.pay(extra)
    return key
def birth(g,extended=True):
    c=Creature(expanded=extended)
    log=[]
    # The launch fixture holds the body until the assembly period closes.
    for tick in range(25):
        options=choices(c,g,tick)
        event={'options':options,'energy':c.energy,'material':c.material}
        if not options or options[0]['score']<=0:
            event['result']='stop';log.append(event);break
        install(c,options[0])
        event.update(result='add',energy=c.energy,material=c.material)
        log.append(event)
    return c,log
def signature(parts):
    return tuple((p['kind'],p['parent'],p['port'],p['roll']) for p in parts)
def branches(parts):
    def branch(i):
        return [parts[i]['kind'],[branch(j) for j,p in enumerate(parts) if p['parent']==i]]
    return [branch(i) for i,p in enumerate(parts) if p['parent']==0]

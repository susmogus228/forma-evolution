"""Deterministic reference rules. Local signals and finite grants come from the caller."""
import json
from math import isfinite, sin, tanh
from copy import deepcopy
from pathlib import Path
PARTS=json.loads(Path(__file__).with_name("parts.json").read_text(encoding="utf8"))
class Denied(ValueError):
    pass

class Creature:
    def __init__(self, expanded=False, energy=560, material=48):
        self.expanded=expanded
        if not 0<=energy<=560 or not 0<=material<=48:raise Denied("initial stock")
        self.energy=energy
        self.material=material
        self.nodes={"core":{"kind":"Core","parent":None,"port":None,"wear":0,"on":True}}
        self.seq=0
        self.grants={}
        self.waste=0.
        self.repair_used=0.
        self.accelerated=False
    def free(self,parent):
        busy={n['port'] for n in self.nodes.values() if n['parent']==parent}
        return [i for i in range(PARTS[self.nodes[parent]['kind']]['outputs']) if i not in busy]
    def add(self,parent,port,kind,roll=0,clear=True):
        if kind not in PARTS or parent not in self.nodes:raise Denied('unknown')
        p=PARTS[kind]
        if kind=="Core" or not self.expanded and not p["base"]:raise Denied("scope")
        if type(port)!=int or port not in self.free(parent):raise Denied("port")
        if roll not in (0,90,180,270):raise Denied('rotation')
        chain=list(self.path(parent))
        if any(a['wear']>=1 for a in chain):raise Denied('damaged')
        if len(chain)>6 or len(self.nodes)>=25:raise Denied('limit')
        if kind=='Encoder' and chain[0]['kind'] not in ('Motor','Servo','Hinge','Slider','Flex','Damper','Spring','Tendon'):raise Denied('parent')
        if kind=='Regen' and chain[0]['kind'] not in ('Motor','Servo','Slider'):raise Denied('parent')
        self.pay(1)
        if not clear:raise Denied('blocked')
        self.pay(p['build']-1,p['material'])
        self.seq+=1
        key=str(self.seq)
        self.nodes[key]=dict(kind=kind,parent=parent,port=port,roll=roll,wear=0,on=True,memory=[],duration=(.75 if getattr(self,'accelerated',False) else 1)*p['build']/10)
        self.accelerated=False
        return key

    def path(self,key):
        while key is not None:
            node=self.nodes[key]
            yield node
            key=node['parent']

    def amount(self,kind):
        return sum(n['kind']==kind and n['wear']<1 for n in self.nodes.values())

    @property
    def capacity(self):
        return 560+140*self.amount("Battery")

    @property
    def space(self):
        return 48+12*self.amount("Storage")

    def pay(self,e,m=0):
        if not (0<=e<=self.energy and 0<=m<=self.material):raise Denied("budget")
        self.energy-=e
        self.material-=m

    def remove(self,key):
        n=self.nodes[key]
        if key=="core" or any(o["parent"]==key for o in self.nodes.values()):raise Denied("leaf")
        refund=.75*PARTS[n['kind']]['material']
        if self.material+refund>self.space-(12 if n['kind']=='Storage' else 0):raise Denied("storage")
        self.pay(3)
        self.material+=refund
        self.waste+=PARTS[n['kind']]['material']-refund
        del self.nodes[key]
        self.energy=min(self.capacity,self.energy)

    def supply(self,event,kind,amount,target=None):
        """One finite allocation from a world adapter, unique within this creature."""
        if event in self.grants or not isfinite(amount) or amount<=0:raise Denied('allocation')
        self.grants[event]=(kind,amount,target)

    def idle(self,seconds):
        # Mechanical support remains payable even for switched off branches.
        if not isfinite(seconds) or seconds<0:raise Denied("time")
        cost=sum(PARTS[p["kind"]]["idle"] for p in self.nodes.values())*seconds
        self.pay(cost)
        return cost

    def act(self,key,**x):
        n=self.nodes[key]
        k=n["kind"]
        chain=list(self.path(key))
        def live(a):return a["on"] and a["wear"]<1
        def limit(v,low,high):return min(high,max(low,v))
        if not live(n) or not live(self.nodes["core"]):raise Denied("offline")
        if any(a["kind"]=="PowerLink" and not live(a) for a in chain):raise Denied("power")
        bill=PARTS[k]["action"]/.95**sum(a["kind"]=="PowerLink" for a in chain)
        val=x.get("value",0)
        if not isinstance(val,(int,float)) or not isfinite(val):raise Denied("input")
        self.pay(bill)
        if k=="Wheel":
            for a in chain[1:]:
                if not live(a):return "free"
                if a["kind"] in ("Regen","Encoder"):continue
                return "driven" if a["kind"]=="Motor" else "free"
        if k=="Motor":return limit(val,-16,16)
        if k=="Servo":return limit(val,-75,75)
        if k=="Slider":return limit(val,152,224)
        if k=="Damper":return -12*val
        if k=="Tendon":return .9*max(0,val)
        if k=="Flex":return limit(val*2,-12,12)
        if k=="Spring":return -.8*(limit(val,158,196)-168)
        if k=="Frame":return abs(val)<=220
        if k=="Panel":return .178*.116*limit(abs(val),0,1)
        if k=="Armor":
            spent=min(max(0,val),1-n["wear"])
            n["wear"]+=spent
            return max(0,val-spent)
        if k=="Gripper":
            tips=x.get("tips",())
            return (limit(val,-10,14),val>0 and len(tips)==2 and tips[0] is not None and tips[0]==tips[1])
        if k=="Pressure":
            if val<=0:return 0
            area=x.get("area",0)
            if not isfinite(area) or area<=0:raise Denied("area")
            return val/area
        if k=="Memory":
            if "write" in x:n["memory"]=(n["memory"]+[deepcopy(x['write'])])[-32:]
            return deepcopy(n["memory"])
        if k=="Monitor":return dict(energy=self.energy,capacity=self.capacity,wear={i:q["wear"] for i,q in self.nodes.items()})
        if k=="Compute":return 8
        if k in ("Range","Contact","Camera","Gyro","Microphone","Accel","Thermal","Resource","Encoder"):
            if "reading" not in x:raise Denied("missing measurement")
            raw=x["reading"]
            if k=='Range' and raw is None:return "no_echo"
            if raw is None:raise Denied("missing measurement")
            if k in ("Gyro","Accel","Encoder"):
                if not isinstance(raw,(list,tuple)) or len(raw)!=(2 if k=="Encoder" else 3):raise Denied("axes")
                if not all(isfinite(i) for i in raw):raise Denied('reading')
                if k=="Encoder" and x.get("target")!=n['parent']:raise Denied("locality")
            if k=="Range" and (not isfinite(raw) or raw<0):raise Denied("range")
            if k=="Contact":return bool(raw)
            if k=="Microphone":return limit(raw,-1,1)
            if k=="Resource":return limit(raw,0,1)
            return deepcopy(raw)
        if k=="Radiator":
            ambient=x.get('ambient',20)
            return val-.12*max(0,val-ambient)
        if k in ('Battery','PowerLink'):return self.capacity if k=='Battery' else .95
        if k in ('Solar','Generator','Regen','Intake','Recycler','Storage','Core'):
            event=x.get('source')
            resource,amount,target=self.grants.get(event) or (None,0,None)
            need={'Solar':'light','Generator':'flow','Regen':'braking','Intake':'energy',
                  'Recycler':'scrap','Storage':'material','Core':'energy'}[k]
            if k=='Core' and event is None:return 8
            if need!=resource or (target is not None and target!=(n['parent'] if k=='Regen' else key)):raise Denied("grant")
            if k=='Regen' and not target:raise Denied('brake source')
            if k in ('Core','Intake','Storage','Recycler') and not x.get('touch'):raise Denied('contact')
            if k in ('Recycler','Storage'):
                gained=amount*(.75 if k=='Recycler' else 1)
                if self.material+gained>self.space:raise Denied('storage')
                self.material+=gained
                self.waste+=amount-gained
            else:
                efficiency={'Solar':.20*limit(val,0,1),'Generator':.45,'Regen':.35,'Intake':.9,'Core':1.}[k]
                gained=min(self.capacity-self.energy,amount*efficiency)
                self.energy+=gained
            self.grants[event]=None
            return gained
        if k=='Repair':
            fix=self.nodes.get(x.get("target"))
            if not fix or not 0<fix['wear']<1:raise Denied('target')
            self.pay(0,1)
            self.repair_used+=1
            fix['wear']=max(0,fix['wear']-.25)
            return fix['wear']
        if k=='Builder':
            self.accelerated=True
            return .75
        if k=='Radio':
            return limit(val,-1,1)
        if k=='Nursery':
            if not x.get("clear"):raise Denied('blocked')
            self.pay(80,6)
            return {'energy':60,'material':2,'memory':[]}
        return None

    def think(self,operation,**x):
        if not self.expanded:raise Denied("scope")
        charge={"Neuron":.002,"Synapse":.001,"Rhythm":.003,"Reflex":.002}
        if operation not in charge:raise Denied("operation")
        self.pay(charge[operation])
        if operation=="Neuron":return tanh(x["total"]+x.get("bias",0))
        if operation=="Synapse":return x["signal"]*x["weight"]
        if operation=="Rhythm":return sin(6.283185307179586*x["time"]*x["hz"]+x.get("phase",0))
        return x.get("signal") is not None and x["signal"]>=x["threshold"]

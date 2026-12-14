"""One deterministic, solitary FORMA trial. No access to the goal from inside the policy."""
from copy import deepcopy
import math,random
import mujoco as mj
import numpy as np
from growth import birth,describe,choices,PARTS,clamp,install
from logic.rules import Denied
from adaptive import LocalControl, adjust
from rig import Rig,DT
from progress import Progress
STEP=.02
STRIDE=round(STEP/DT)
LIMIT=20.
GOAL=10.
LEGACY_GOAL=2.

def finish_score(seconds,energy,distance):
    # Only archived two-metre experiments used an energy bonus.
    return 100-seconds+(.0001*energy if distance==LEGACY_GOAL else 0.)

# A fixed material payload makes mass independent of how many pieces are mounted.
STOCK=11.0

def signals(r,c,previous):
    m,d=r.m,r.d
    obs={}
    for i,k,j in r.sensors:
        if k=='Gyro':
            v=d.xmat[j].reshape(3,3).T@d.cvel[j,:3]
            obs['gyro']=float(np.tanh(v[0]))
        elif k=='Accel':
            a=np.zeros(6);mj.mj_objectVelocity(m,d,mj.mjtObj.mjOBJ_BODY,j,a,0)
            v=a[3:].copy()
            if i in previous:
                obs['accel']=float(np.tanh((d.xmat[j].reshape(3,3).T@(v-previous[i]))[2]/5))
            previous[i]=v
        elif k=='Encoder':
            pr=r.parts[i]['parent']
            obs['strain']=float(np.tanh(abs(d.joint(f'j{pr}_1').qvel[0])/4))
        elif k=='Range':
            z=d.xmat[j].reshape(3,3)[:,2].copy()
            dist=mj.mj_ray(m,d,d.xpos[j]+.0001*z,z,np.array([1,0,0,0,0,0],np.uint8),True,j,None)
            obs['range']=float(dist) if 0<=dist<=3 else None
        elif k=='Monitor':obs['charge']=c.energy/c.capacity
        elif k in ('Contact','Pressure'):
            total=0
            for a,z in enumerate(d.contact):
                if i not in r.which[z.geom]:continue
                f=np.zeros(6);mj.mj_contactForce(m,d,a,f);total+=max(0,f[0])
            if k=='Contact':obs['touch']=max(obs.get('touch',0),int(total>0))
            else:obs['pressure']=float(np.tanh(total/60))
    return obs
def layout(r,g):
    seq=[]
    for i,s,k,_ in r.channels:
        pr=i
        while r.parts[pr]['parent']>0:pr=r.parts[pr]['parent']
        root=r.parts[pr]['port']
        side={'OUT_NY':-1,'OUT_PY':1}.get(root,0)
        front={'OUT_NX':-1,'OUT_PX':1}.get(root,0)
        noise=random.Random(g['seed']+i*11).uniform(-1,1)*g['variation']
        phase=g['phase']+side*g['sync']*math.pi/2+front*g['steering']*math.pi+noise*3
        # Opposed flanges have opposite local axes. This convention also holds for a lone motor.
        turn=(side or 1)*g['drive']*(1+side*g['steering']*.4+noise)
        seq.append((k,s,phase,turn))
    return seq
def command(r,policy,g,angle,fb,scale,drive=1.,amplitude=1.):
    for j,(k,s,p,turn) in enumerate(policy):
        a=math.sin(angle+p+fb)*g['amplitude']
        if k!='Motor':a*=amplitude
        if k=='Motor':v=clamp(turn*drive*(1+a*.24+fb*.2),-16,16)
        elif k=='Servo':v=clamp(a,-1.3,1.3)
        elif k=='Slider':v=.002+.036*clamp(a,-1,1)
        else:v=(1 if s==1 else -1)*(.035+.2*clamp(a,-1,1))
        r.d.ctrl[j]=v*scale
def trial(g,terrain='flat',surface='concrete',record=False,extended=True,passive=False,limit=LIMIT,distance=GOAL,track=False):
    adaptive=bool(g.get('adaptive'))
    control=LocalControl() if adaptive and not passive else None
    tread=bool(g.get('tread'))
    rig_options={'tread':True} if tread else {}
    c,log=birth(g,extended)
    def stock(c):return STOCK-sum(PARTS[n['kind']]['mass'] for n in list(c.nodes.values())[1:])
    r=Rig(describe(c),terrain,surface,stock(c),**rig_options)
    # If an attachment clashes, keep the legal prefix and account for the failed probe.
    block=r.collision()
    if block:
        cut=block[0]
        for j in range(c.seq,cut-1,-1):
            kind=c.nodes.pop(str(j))['kind']
            cfg=PARTS[kind]
            c.energy+=cfg['build']+(4 if tread and kind=='Wheel' else 0)
            c.material+=cfg['material']
        c.seq=cut-1;c.pay(1)
        log=log[:cut]
        log[-1].update(result='blocked',energy=c.energy,material=c.material)
        r=Rig(describe(c),terrain,surface,stock(c),**rig_options)
        assert not r.collision()
    n0=len(c.nodes)
    frames=[];events=[];models=[]
    if record:models.append((0,r))
    budget=dict(birth=560-c.energy,idle=0.,control=0.,sensing=0.,work=0.,growth=0.)
    def spend(key,price):
        price=float(price)
        if price>c.energy:return False
        c.pay(price);budget[key]+=price
        return True
    def snap(t):
        if record:
            frames.append([round(t,4),round(c.energy,4),len(c.nodes),*r.pose()])
    snap(0)
    policy=layout(r,g)
    driven=policy;drive=amplitude=1.
    def configure():
        if control:
            control.configure([k for k,_,_,_ in policy],r.m.actuator_forcerange[:,1],25)
    configure()
    tracker=Progress(STEP) if track else None
    peak_x=peak_time=0.
    attempts=0;previous_try=-3
    refused=set()
    def proposal(a):return (a['parent'],a['slot'],a['kind'],a['roll'])
    prev={};last={};updates={};predictions={};pending=None
    t=angle=fb=0.;tempo=1.;down=False;status='time'
    tried=False;initial=c.energy;accepted=False
    for step in range(round(limit/STEP)):
        if step%25==0:
            mj.mj_forward(r.m,r.d)
            charge=c.energy/c.capacity
            if not adaptive or c.amount('Monitor'):
                if charge<.2:down=True
                if charge>.35:down=False
            sense=sum(PARTS[k]['action'] for _,k,_ in r.sensors)
            if not spend('sensing',sense):status='energy';break
            obs=signals(r,c,prev)
            # Local two-second prediction error is private to this life.
            now=step//25
            if not adaptive and now-4 in last:
                key,guess,e0=last.pop(now-4)
                measured=(e0-c.energy)/80.
                predictions[key]=guess+.1*(measured-guess)
            signal=sum(v for k,v in obs.items() if v is not None and k not in ('range','charge'))
            if obs.get('range') is not None:signal+=1-obs['range']/3
            fb=math.tanh(signal)*g['feedback']
            if control:
                info=control.decide(obs)
                driven,tempo,drive,amplitude=adjust(policy,control.mode)
                if record:updates[now]=dict(signals=obs,pace=tempo,**info)
                grow=pending is None and control.wants_growth(now,previous_try,attempts,g['growth'])
            else:
                mode=max((.8,1.,1.2),key=lambda a: (a-1)*fb-.85*(a-1)**2-predictions.get(a,0)*.06)
                tempo=mode
                last[now]=(mode,predictions.get(mode,0),c.energy)
                if record:updates[now]=dict(signals=obs,pace=mode,estimates=predictions.copy())
                grow=not tried and step==50 and not passive
            # Creation takes physical time. An adaptive retry cannot overlap a
            # pending installation or repeat a known obstructed socket choice.
            if grow:
                tried=True
                opts=choices(c,g,100+attempts,obs)
                if adaptive:
                    opts=[a for a in opts if proposal(a) not in refused and
                          PARTS[a['kind']]['mass']<=stock(c)+1e-9]
                    attempts+=1;previous_try=now
                event=dict(time=t,options=opts,signals=obs,energy=c.energy,result='stop')
                if control:event.update(attempt=attempts,reason=info['issue'] or ('idle' if not policy else 'growth'))
                events.append(event)
                if opts and opts[0]['score']>0 and c.energy>=opts[0]['cost']:
                    a=opts[0]
                    pending=(step+round(a['cost']/10/STEP),a)
                    spend('growth',1)
                    event.update(result='building',energy=c.energy,due=round(pending[0]*STEP,3))
            if not spend('control',.2+(.0 if passive else r.command)+.54*c.amount('Compute')):
                status='energy';break
        if pending and step==pending[0]:
            _,a=pending;pending=None
            event=dict(time=t,options=[a],result='budget')
            if adaptive:
                previous_try=step//25
                event.update(attempt=attempts)
            c1=None
            if c.energy>=a['cost']-1 and c.material>=a['material']:
                c1=deepcopy(c);c1.energy+=1
                try:install(c1,a)
                except Denied as error:
                    if not adaptive:raise
                    c1=None;event.update(result='blocked',detail=str(error))
            if c1 is not None:
                r1=Rig(describe(c1),terrain,surface,stock(c1),**rig_options)
                mj.mj_forward(r.m,r.d)
                delta=r1.transplant(r)
                # A newly added channel can begin moving before the next
                # control tick. Settle the first command on installation.
                extra=max(0.,r1.command-r.command) if adaptive else 0.
                if delta is None:event['result']='blocked'
                elif c1.energy>=delta+extra:
                    c1.pay(delta);budget['growth']+=a['cost']-1+delta
                    if extra:c1.pay(extra);budget['control']+=extra
                    c,r=c1,r1;policy=layout(r,g)
                    configure()
                    if control:driven,tempo,drive,amplitude=adjust(policy,control.mode)
                    else:driven=policy
                    accepted=True;event.update(result='add',transfer=delta)
                    if record:models.append((t,r))
                    snap(t)
            if adaptive and event['result']=='blocked':refused.add(proposal(a))
            event.update(energy=c.energy,material=c.material)
            events.append(event)
        if not spend('idle',r.idle*STEP):status='energy';break
        m,d=r.m,r.d
        if passive:m.opt.disableflags|=mj.mjtDisableBit.mjDSBL_ACTUATION
        else:command(r,driven,g,angle,fb,.4 if down else 1.,drive,amplitude)
        angle+=STEP*g['pace']*tempo*math.tau
        save=(d.qpos.copy(),d.qvel.copy()) if c.energy<100 else None
        mj.mj_step(m,d,nstep=STRIDE)
        if abs(d.time-(t+STEP))>1e-6 or not np.all(np.isfinite(d.qpos)) or max(abs(d.qvel))>500:
            raise ArithmeticError("unstable simulation")
        # Rectangular quadrature of joint power. Negative work is dissipated, no regeneration.
        if m.nu and not passive:
            price=STEP*(np.abs(d.actuator_force*d.actuator_velocity)@r.losses)/.72
            if not spend('work',price):
                if save is None:raise ArithmeticError("outlier power")
                d.qpos[:],d.qvel[:]=save;d.time=t
                mj.mj_forward(m,d);status='energy';break
            if control:control.sample(d.ctrl,d.actuator_force,d.actuator_velocity,price)
        t=round((step+1)*STEP,5)
        # External measurements only. No position or finish data are passed
        # to the local controller or to the assembly proposal generator.
        if adaptive and d.qpos[0]>peak_x:peak_x,peak_time=float(d.qpos[0]),t
        if tracker:tracker.advance(float(d.qpos[0]),pending is not None)
        if abs(d.qpos[1])>1:status='side'
        elif d.qpos[0]>=distance:status='finish'
        elif d.qpos[0]<-2:status='back'
        if step%2==1 or status!='time':
            mj.mj_forward(m,d)
            snap(t)
        if status!='time':break
    mj.mj_forward(r.m,r.d)
    if record and (frames[-1][0]!=t or frames[-1][1]!=round(c.energy,4)):snap(t)
    x,y=map(float,r.d.qpos[:2])
    assert abs(560-sum(budget.values())-c.energy)<1e-6
    score=(finish_score(t,c.energy,distance) if status=='finish' else x-.35*abs(y)-(.2 if status=='side' else 0))
    if pending:events.append(dict(time=t,result='interrupted',energy=c.energy,options=[pending[1]]))
    outcome=dict(status=status,x=x,y=y,seconds=t,score=score,energy=c.energy,startEnergy=initial,tread=tread,
                 startCount=n0,parts=r.parts,nu=r.m.nu,nj=r.m.njnt-1,added=accepted,bill=budget,events=events)
    if adaptive:
        outcome.update(adds=len(c.nodes)-n0,peakX=peak_x,peakTime=peak_time,
                       motion=control.changes if control else 0)
    if tracker:outcome['progress']=tracker.result(x,status=='finish')
    if record:outcome.update(frames=frames,log=log,updates=updates,models=models)
    return outcome

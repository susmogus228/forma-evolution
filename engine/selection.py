"""Unbounded selection. Each personal controller is created by trial, never inherited."""
from copy import deepcopy
import random
from growth import seed_genome,mutate
from trial import trial,GOAL,LEGACY_GOAL,finish_score

POP=32
def initial(seed):
    rng=random.Random(seed)
    founders=[seed_genome(rng) for _ in range(POP)]
    for g in founders:g.update(adaptive=True,tread=bool(rng.getrandbits(1)))
    return dict(distance=GOAL,generation=0,cohort=[(g,None,[]) for g in founders],rng=rng.getstate(),
                best=None,plateau=0)
def fitness(o,distance=GOAL):
    raw=race_score(o,distance)
    if distance!=GOAL or o['status']=='finish':return raw
    return raw-o.get('progress',{}).get('penalty',0.)

def race_score(o,distance=GOAL):
    if o['status']=='finish':return finish_score(o['seconds'],o['energy'],distance)
    # Credit partial traversal even after relapse. Do not rank by overshoot at the back boundary.
    end=max(-2.,min(distance,o['x']))
    peak=max(0.,min(distance,o['peakX']))
    progress=.48*end+.52*peak
    if o['status']=='back':
        return -1.1+.48*peak+.024*o['seconds']-.07*abs(o['y'])
    efficiency=.07*peak*(1-o['peakTime']/20.)
    return progress+efficiency-.14*abs(o['y'])-(.22 if o['status']=='side' else 0.)
def shape(o):
    # Group mechanically equivalent rotations of axially symmetric parts.
    return tuple(sorted((p['port'],p['kind'],p['parent'],
        p['roll'] if p['kind'] in ('Hinge','Servo','Flex','Fork','Gripper') else 0)
        for p in o['parts']))
def parents(row,diversify=False):
    ranked=sorted(row,key=lambda z:(-z['score'],z.get('draw',0)))
    # A passive brake may win a downhill drift contest. Preserve that record,
    # but if nobody progresses, keep alternatives capable of producing work.
    if ranked[0]['generation']>=3 and max(z['x'] for z in row)<=0:
        ranked[1:]=sorted(ranked[1:], key=lambda z:(
            z['bill']['work']>0.1, z['peakX'], z['score']), reverse=True)
    if diversify:
        # Prefer alternatives to the leading family while retaining the absolute winner.
        family=ranked[0]['family']
        ranked[1:]=sorted(ranked[1:],key=lambda z:z['family']==family)
    selected=[];seen=set()
    for z in ranked:
        key=shape(z)
        if key in seen:continue
        selected.append(z);seen.add(key)
        if len(selected)==4:return selected
    ids={z['id'] for z in selected}
    return (selected+[p for p in ranked if p['id'] not in ids])[:4]
def descendant(g,r,j,stale):
    ops=[]
    if j==1:
        child=deepcopy(g);child['tread']=not child['tread']
        return child,['tread']
    h=deepcopy(g)
    if j==2:
        h['drive']=max(-16,min(16,h['drive']+r.gauss(0,3)))
        h['steering']=max(-1,min(1,h['steering']+r.gauss(0,.18)))
        ops+=['drive','steering']
    if j==3:
        h['drive']=-h['drive'];ops.append('drive')
    if j in (6,7) or (stale>=6 and j==5):
        h['seed']=r.getrandbits(30);ops.append('seed')
    if stale>=5 and j==7:
        # A broad mutation retains some inherited weights while reopening the search.
        sample=seed_genome(r)
        for name in sample:
            if r.random()<.65:
                h[name]=sample[name];ops.append(name)
    for _ in range(r.randint(1,2 if j<=2 else 5)):
        h,op=mutate(h,r);ops.append(op)
    if r.random()<.13:h['tread']=not h['tread'];ops.append('tread')
    return h,ops
def record_of(z):
    return {k:z[k] for k in ('id','generation','genome','status','x','peakX','seconds','score')}

def breed(top,rng,stale,extended,previous_refresh=0):
    # The first child of each parent remains an unchanged control.
    reduced=extended and stale>=15
    refresh=reduced and stale>=30 and stale-previous_refresh>=15
    sizes=[4,7,7,6] if refresh else [4,10,9,9] if reduced else [8]*4
    if reduced:
        # Split four slots across all selected carriers of the leading lineage
        # when there is a competing family to receive the rest.
        held=[i for i,p in enumerate(top) if p['family']==top[0]['family']]
        other=[i for i in range(len(top)) if i not in held]
        if other:
            for group,count in ((held,4),(other,sum(sizes)-4)):
                for j,i in enumerate(group):
                    sizes[i]=count//len(group)+int(j<count%len(group))
    offspring=[];families=[]
    for p,size in zip(top,sizes):
        families.append(p['family'])
        offspring.append((p['genome'],p['id'],[]))
        for j in range(1,size):
            depth=max(6,stale) if p['generation']>=3 and top[0]['x']<=0 else stale
            if reduced and (j>=8 or (p is top[0] and j==3)):
                # Explore controller settings without losing a viable assembly plan.
                child=deepcopy(p['genome'])
                child['steering']=max(-1,min(1,child['steering']+rng.gauss(0,.12)))
                child['variation']=max(0,min(1.4,child['variation']+rng.gauss(0,.12)))
                ops=['steering','variation']
            else:
                child,ops=descendant(p['genome'],rng,j,depth)
            # A new assembly seed opens a new design branch, retaining parentage.
            families.append(p['family'] if child['seed']==p['genome']['seed'] else
                            p['generation']*POP+len(offspring))
            offspring.append((child,p['id'],ops))
    while len(offspring)<POP:
        g=seed_genome(rng)
        g.update(adaptive=True,tread=bool(rng.getrandbits(1)))
        families.append(top[0]['generation']*POP+len(offspring))
        offspring.append((g,None,['founder']))
    return offspring,families,dict(plateau=stale,quotas=sizes,fresh=POP-sum(sizes))

def simulate(args):
    # Workers spawned by the previous server version receive three fields.
    if len(args)==3:args=(*args,LEGACY_GOAL)
    g,terrain,surface,distance,*flags=args
    o=trial(g,terrain,surface,distance=distance,track=bool(flags and flags[0]))
    o['score']=fitness(o,distance)
    return o
def next_step(state,terrain,surface,pool):
    cohort=state['cohort'];n=state['generation'];rng=random.Random()
    version,raw,gauss=state['rng'];rng.setstate((version,tuple(raw),gauss))
    distance=state.get('distance',LEGACY_GOAL)
    args=[(g,terrain,surface,distance,distance==GOAL) for g,_,_ in cohort]
    # Bound memory per step. No cache with run lifetime.
    outcomes=list(pool.map(simulate,args))
    row=[dict(id=n*POP+i,generation=n+1,number=i+1,genome=g,parent=parent,
             mutations=ops,**o) for i,((g,parent,ops),o) in enumerate(zip(cohort,outcomes))]
    # A draw only breaks exact finish ties. Preserve its result with the generation.
    if distance!=LEGACY_GOAL:
        finished=[z for z in row if z['status']=='finish']
        if len({z['seconds'] for z in finished})<len(finished):
            for z,number in zip(finished,rng.sample(range(len(finished)),len(finished))):
                z['draw']=number
    extended=distance==GOAL
    for i,z in enumerate(row):
        z['family']=state['families'][i] if 'families' in state else (z['parent'] if z['parent'] is not None else z['id'])
    # Compare the race itself across versions. A smaller fine alone is not a record.
    record=max(row,key=lambda z:(race_score(z,distance),-z.get('draw',0)))
    best=race_score(record,distance)
    stale=0 if state['best'] is None or best>state['best']+.001 else state['plateau']+1
    top=parents(row,extended and stale>=15)
    offspring,families,plan=breed(top,rng,stale,extended,state.get('lastRefresh',0))
    new=dict(distance=distance,generation=n+1,rng=rng.getstate(),cohort=offspring,
             best=best if not stale else state['best'],plateau=stale)
    if extended:
        # Keep an independent copy even when the family loses breeding slots.
        champion=state.get('champion')
        if champion is None or best>champion['score']:champion=dict(record_of(record),score=best)
        new.update(families=families,champion=champion,selection=plan,
                   lastRefresh=stale if plan['fresh'] else state.get('lastRefresh',0) if stale else 0)
    return new,row,top
def summary(row,top):
    w=top[0]
    return dict(generation=w['generation'],finishes=sum(z['status']=='finish' for z in row),
                diversity=len(set(map(shape,row))),parents=len(set(map(shape,top))),
                reactions=sum(z['motion']>0 for z in row),adds=sum(z['added'] for z in row),
                **{k:w[k] for k in ('x','seconds','status','peakX','motion','energy','score','id')})

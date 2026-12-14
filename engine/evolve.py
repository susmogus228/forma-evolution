"""Deterministic truncation selection, explicit family records, no templates."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from concurrent.futures import ProcessPoolExecutor
import gzip,json,random,time
from growth import HOME,seed_genome,mutate
from trial import trial,GOAL
from rig import MAPS,SURF
def evaluate(args):return trial(*args)
def evolve(pool,terrain,surface,seed=41,generations=30,progress=None,extended=True):
    rng=random.Random(seed)
    cohort=[(seed_genome(rng),None,[]) for _ in range(32)]
    history=[];best=None
    # Only exact genome matches in the same environment reuse a deterministic trial.
    cache={}
    for n in range(generations):
        keys=[json.dumps(g,sort_keys=True) for g,_,_ in cohort]
        fresh={k:z[0] for k,z in zip(keys,cohort) if k not in cache}
        args=[(g,terrain,surface,False,extended) for g in fresh.values()]
        for k,o in zip(fresh,pool.map(evaluate,args)):cache[k]=o
        row=[]
        for idx,((g,parent,mutations),key) in enumerate(zip(cohort,keys)):
            row.append(dict(id=n*32+idx,generation=n+1,number=idx+1,genome=g,parent=parent,
                            mutations=mutations,**cache[key]))
        history.extend(row)
        top=sorted(row,key=lambda z:-z['score'])[:4]
        best=top[0]
        if progress:progress(n+1,generations,best,row)
        cohort=[]
        for p in top:
            cohort.append((p['genome'],p['id'],[]))
            for _ in range(7):
                g=p['genome'];ops=[]
                for j in range(rng.randint(1,5)):
                    g,op=mutate(g,rng);ops.append(op)
                cohort.append((g,p['id'],ops))
    data=dict(distance=GOAL,seed=seed,terrain=terrain,surface=surface,extended=extended,generations=generations,unique=len(cache),
              history=history,winner=best['id'])
    return data
def save(data,folder):
    folder.mkdir(parents=True,exist_ok=True)
    name=data['terrain']+'-'+data['surface']
    target=folder/(name+'.json.gz')
    with gzip.open(target.with_suffix('.tmp'),'wt',encoding='utf8',compresslevel=4) as f:
        json.dump(data,f,separators=(',',':'),allow_nan=False)
    target.with_suffix('.tmp').replace(target)
def load(file):
    with gzip.open(file,'rt',encoding='utf8') as f:return json.load(f)
def batch():
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--seed',type=int,default=41);p.add_argument('--gens',type=int,default=30)
    p.add_argument('--worlds',nargs='*',default=[a+'-'+b for a in MAPS for b in SURF])
    p.add_argument('--workers',type=int,default=9)
    p.add_argument('--base',action='store_true')
    p.add_argument('--output',default='runs')
    opt=p.parse_args();start=time.time()
    with ProcessPoolExecutor(max_workers=opt.workers) as pool:
        for name in opt.worlds:
            a,b=name.split('-')
            assert a in MAPS and b in SURF
            def notify(n,total,o,row):
                if n%5==0 or n==1:
                    print(round(time.time()-start,1),name,n,o['status'],round(o['x'],3),o['seconds'],
                          sum(x['status']=='finish' for x in row),o['id'],flush=True)
            result=evolve(pool,a,b,opt.seed,opt.gens,notify,not opt.base)
            save(result,HOME/opt.output)
if __name__=='__main__':batch()

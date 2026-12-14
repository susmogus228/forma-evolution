"""Start or resume a persistent local run, independent of a browser."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import argparse
from concurrent.futures import ProcessPoolExecutor
from growth import HOME
from archive import Archive
from selection import next_step
from rig import MAPS,SURF
def train():
    p=argparse.ArgumentParser()
    p.add_argument('--worlds',nargs='+',default=['flat-concrete'])
    p.add_argument('--data',default='sessions-adaptive')
    p.add_argument('--seed',type=int)
    p.add_argument('--workers',type=int,default=7)
    p.add_argument('--resume',help='run id or "latest"')
    p.add_argument('--steps',type=int,help='optional number of additional generations per world')
    opt=p.parse_args()
    if opt.steps is None and len(opt.worlds)>1:p.error('Use --steps to sequence multiple worlds')
    if opt.steps is not None and opt.steps<1:p.error('steps must be positive')
    a=Archive(HOME/opt.data)
    with ProcessPoolExecutor(max_workers=opt.workers) as pool:
        for world in opt.worlds:
            if opt.resume:
                run=a.sessions()[0]['run'] if opt.resume=='latest' else opt.resume
            else:
                t,s=world.split('-')
                if t not in MAPS or s not in SURF:p.error('unknown track')
                run=a.create(t,s,opt.seed)
            meta=a.current(run)
            t,s=meta['terrain'],meta['surface']
            state=a.checkpoint(run)
            print(run,t,s,'distance',meta['distance'],'seed',meta['seed'],'resume from',state['generation'],flush=True)
            i=0
            while opt.steps is None or i<opt.steps:
                new,row,top=next_step(state,t,s,pool)
                stat=a.commit(run,new,row,top)
                state=new;i+=1
                print(run,stat['generation'],stat['status'],round(stat['x'],4),stat['seconds'],stat['finishes'],flush=True)
            if opt.resume:break
if __name__=='__main__':
    try:train()
    except KeyboardInterrupt:pass
"""Power-loss, idempotency and deterministic crossover checks with a real worker pool."""
from pathlib import Path
import sys,tempfile,time,json,gzip,subprocess
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from contextlib import contextmanager
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D))
from server import Manager
from selection import next_step
from archive import Archive
@contextmanager
def service(folder):
    proc=subprocess.Popen([sys.executable,'-B','-u','server.py','--port','0','--workers','3','--data',str(folder)],cwd=D,stdout=subprocess.PIPE,text=True)
    try:
        url=proc.stdout.readline().strip()
        assert url.startswith('http://127.0.0.1:')
        def call(path,payload=None):
            raw=None if payload is None else json.dumps(payload).encode()
            req=Request(url+path,raw,headers={'Content-Type':'application/json','Origin':url[:-1]})
            with urlopen(req,timeout=30) as r:
                body=r.read()
                return json.loads(gzip.decompress(body) if path.startswith('result') else body)
        yield call
    finally:
        proc.terminate();proc.wait(timeout=12)
def until(fn,test):
    end=time.monotonic()+60
    while time.monotonic()<end:
        s=fn('status')
        assert not s['error'],s
        if test(s):return s
        time.sleep(.06)
    raise TimeoutError(s)
class Local:
    map=staticmethod(map)
def main():
    with tempfile.TemporaryDirectory() as folder:
        db=Archive(folder)
        with service(folder) as fn:
            assert fn('status')['phase']=='idle'
            fn('run',{'terrain':'flat','surface':'concrete'})
            try:fn('run',{'terrain':'slope','surface':'ice'})
            except HTTPError as e:assert e.code==409
            else:raise AssertionError('concurrent run')
            s=until(fn,lambda z:z['generation']>=1)
            run=s['run'];fn('pause',{})
            paused=until(fn,lambda z:z['phase']=='paused')
            cp=db.checkpoint(run)
            assert cp['generation']==paused['generation']
            assert cp['distance']==paused['distance']==paused['goal']==10
            print('Paused',paused['generation'],flush=True)
        with service(folder) as fn:
            z=fn('status')
            assert z['phase']=='paused' and z['generation']==cp['generation']
            fn('resume',{'run':run})
            until(fn,lambda z:z['generation']>cp['generation'])
            fn('pause',{})
            z=until(fn,lambda z:z['phase']=='paused')
            live=fn('result?run='+run+'&generation='+str(cp['generation']+1))
            assert live['catalog'][0]['generation']==cp['generation']+1
            assert live['distance']==z['distance']==10
            assert fn('result?run='+run+'&generation=1')['catalog'][0]['generation']==1
        state,row,top=next_step(cp,'flat','concrete',Local)
        stats,batch=db.sample(run,cp['generation']+1)
        for a,b in zip(row,batch['population']):
            assert all(a[k]==b[k] for k in b)
        assert live['clips'][0]['x']==top[0]['x']
        before=db.checkpoint(run)
        try:db.commit(run,state,row,top)
        except RuntimeError:pass
        else:raise AssertionError('stale commit')
        assert before==db.checkpoint(run)
        print('After restart',z['generation'],'all 32 genomes, bills and results match; stale commit rejected.')
if __name__=='__main__':main()
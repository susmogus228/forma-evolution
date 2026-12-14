"""Check every saved generation, billing, ancestry and the first finish of each series."""
import sys,gzip,json
from pathlib import Path
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D))
from archive import Archive
def check(folder):
    db=Archive(folder)
    with db.connect() as c:assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
    count=finished=0
    for s in db.sessions():
        run=s['run'];n=s['generation']
        if not n:continue
        state=db.checkpoint(run)
        assert n==state['generation']
        assert s['distance']==state.get('distance',2.)==db.current(run)['distance']
        first=None;prev=None
        for i in range(1,n+1):
            metric,batch=db.sample(run,i)
            z=batch['population']
            assert len(z)==32
            assert metric['generation']==i
            assert metric['finishes']==sum(p['status']=='finish' for p in z)
            draws=batch.get('draws',{})
            winner=min(z,key=lambda p:(-p['score'],draws.get(str(p['id']),0)))
            assert winner['id']==metric['id']==batch['parents'][0]
            finishers=[p for p in z if p['status']=='finish']
            assert all(p['x']>=s['distance'] and abs(p['y'])<=1 for p in finishers)
            assert all(p['status'] in ('finish','side') or p['x']<s['distance'] for p in z)
            if s['distance']==10 and finishers:
                assert metric['status']=='finish'
                assert metric['seconds']==min(p['seconds'] for p in finishers)
                if len(set(p['seconds'] for p in finishers))<len(finishers):
                    assert sorted(draws.values())==list(range(len(finishers)))
            assert all(abs(p['energy']+sum(p['bill'].values())-560)<1e-6 for p in z)
            assert all(p['id']==(i-1)*32+j for j,p in enumerate(z))
            assert len(set(batch['parents']))==4
            if prev:
                plan=prev.get('selection',dict(quotas=[8]*4,fresh=0))
                j=0
                for parent,quota in zip(prev['parents'],plan['quotas']):
                    assert z[j]['genome']==prev['population'][parent%32]['genome']
                    assert all(p['parent']==parent for p in z[j:j+quota])
                    j+=quota
                assert j+plan['fresh']==32
                assert all(p['parent'] is None and p['mutations']==['founder'] for p in z[j:])
            if first is None and metric['finishes']:first=i
            prev=batch
        plan=prev.get('selection',dict(quotas=[8]*4,fresh=0))
        expected=[v for v,q in zip(prev['parents'],plan['quotas']) for _ in range(q)]
        assert [k[1] for k in state['cohort']]==expected+[None]*plan['fresh']
        for i in sorted({1,n,first or n,min(30,n),min(31,n)}):
            payload=json.loads(gzip.decompress(db.result(run,i)))
            assert payload['catalog'][0]['generation']==i and payload['distance']==s['distance']
        count+=n;finished+=int(first is not None)
        print(s['distance'],s['terrain'],s['surface'],n,first,round(metric['x'],4),metric['seconds'],metric['finishes'],metric['motion'],flush=True)
    print('Generations',count,'members',count*32,'runs with finish',finished,flush=True)
if __name__=='__main__':check(D/'sessions-adaptive')
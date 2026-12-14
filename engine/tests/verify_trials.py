"""Validate recorded ancestry, ledger, MuJoCo bodies and the actual offline payloads."""
import sys,json,base64,gzip
from pathlib import Path
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D))
from evolve import load,trial
from growth import PARTS,birth,describe
from playback import audit,paths
import mujoco as mj
def check():
    reports=[];gap=0.;frames=0;all_parts=set()
    for file in sorted((D/'runs').glob('*.json.gz')):
        d=load(file);h=d['history'];k=file.name.split('.')[0]
        assert len(h)==960
        assert d['winner']==max(h[-32:],key=lambda z:z['score'])['id']
        for i,z in enumerate(h):
            all_parts.update(p['kind'] for p in z['parts'])
            assert i==z['id'] and i//32+1==z['generation']
            assert 0<=z['energy']<=560 and abs(sum(z['bill'].values())+z['energy']-560)<1e-6
            assert z['startCount']+int(z['added'])==len(z['parts'])<=25
            if i>=32:
                parent=h[z['parent']]
                assert parent['generation']==z['generation']-1
                if i%8==0:assert parent['genome']==z['genome']
            assert 'parts' not in z['genome']
        for i in range(32,960,32):
            elite=sorted(h[i-32:i],key=lambda z:-z['score'])[:4]
            assert [z['parent'] for z in h[i:i+32]]==[e['id'] for e in elite for _ in range(8)]
        proof=D/'proof'/k
        js=(D/'web'/'replays'/(k+'.js')).read_text()
        rep=json.loads(gzip.decompress(base64.b64decode(js.split("'")[3])))
        assert rep['count']==30
        for i,z in enumerate(rep['catalog']):
            a=h[z['id']];clip=rep['clips'][z['clip']]
            assert all(a[key]==clip[key] for key in ('parts','x','y','seconds','status','energy','events','bill'))
            if 0<i<30:assert rep['catalog'][i-1]['id']==a['parent']
            assert clip['frames'][-1][0]==a['seconds'] and abs(clip['frames'][-1][3]-a['x'])<1e-6
            assert clip['frames'][0][2]==a['startCount']
            # Match actual construction order, including a rejected collision at birth.
            c,_=birth(a['genome'],d['extended'])
            assert describe(c)[:a['startCount']]==a['parts'][:a['startCount']]
            for f in clip['frames']:
                assert len(f)==3+7*sum(p['count'] for p in clip['parts'][:f[2]])
        for z in json.loads((proof/'audit.json').read_text())['proof']:
            a=h[z['id']];assert paths(a['parts'])==z['paths']
            gap=max(gap,z['maxGapMM']);frames+=z['frames']
            for j in range(1+int(a['added'])):
                m=mj.MjModel.from_xml_path(str(proof/("body-%s-%s.xml"%(z['id'],j))))
                assert m.nbody==1+sum(p['count'] for p in a['parts'][:a['startCount']+j])
                if j==int(a['added']):assert m.nu==a['nu'] and m.njnt-1==a['nj']
        win=h[d['winner']]
        reports.append(dict(world=k,unique=d['unique'],last=sum(z['status']=='finish' for z in h[-32:]),
                        seconds=win['seconds'],x=round(win['x'],5),status=win['status'],grows=sum(z['added'] for z in h)))
        if k=='flat-concrete':
            for i in [7,44,884,928,17]:
                a=h[i];out=trial(a['genome'],record=True,distance=d.get('distance',2.))
                assert out['x']==a['x'] and out['energy']==a['energy']
                audit(out)
            assert h[44]['parent']==7 and h[7]['startCount']==13 and h[44]['startCount']==5
            assert sum(z['added'] and z['status']=='finish' for z in h)==0
            off=trial(win['genome'],passive=True);assert abs(off['x'])<.001 and off['status']=='time'
            print('Passive control x =',off['x'])
    assert len(reports)==9 and gap<.01
    print(json.dumps(dict(summary=reports,maxGapMM=gap,distinctRecordedFrames=frames,typesObserved=len(all_parts),
                     notObserved=sorted(set(PARTS)-all_parts)),indent=2))
if __name__=='__main__':check()

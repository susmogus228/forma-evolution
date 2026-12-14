"""Re-simulate the actual winner lineage; validate every frame before serving."""
import base64,gzip,json,os
import numpy as np
from growth import HOME,PARTS,signature,branches
from rig import attachment,driven
from evolve import load,trial
from trial import LEGACY_GOAL

def matrices(q):
    w,x,y,z=q.T
    return np.stack([1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y),
               2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x),
               2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y)],axis=1).reshape(-1,3,3)
def audit(o):
    err=angle=0.
    for t,r in o['models']:
        parts=r.parts
        seq=[f[3:] for f in o['frames'] if f[2]==len(parts)]
        assert seq
        poses=np.array(seq).reshape(len(seq),-1,7)
        assert poses.shape[1]==len(r.ids)==r.m.nbody-1
        assert r.m.nu==sum(1 if p['kind'] in ('Servo','Slider','Motor') else 2 if p['kind']=='Gripper' else 0 for p in parts)
        index=np.cumsum([0]+[p['count'] for p in parts])
        for i,p in enumerate(parts):
            for s in range(p['count']):
                bid=r.m.body(f'm{i}_{s}').id;assert bid==r.ids[index[i]+s]
                if s:assert r.m.joint(f'j{i}_{s}').id>0
            if not i:continue
            pr=p['parent'];j=index[pr+1]-1
            assert r.m.body_parentid[r.ids[index[i]]]==r.ids[j]
            a=poses[:,j];b=poses[:,index[i]];A=attachment(parts,p)
            rot=matrices(a[:,3:])
            err=max(err,float(np.linalg.norm(a[:,:3]+rot@A[:3,3]-b[:,:3],axis=1).max()))
            target=rot@A[:3,:3];obs=matrices(b[:,3:])
            if p['kind']=='Wheel' and not driven(parts,p):
                target=target[:,:,2];obs=obs[:,:,2]
            angle=max(angle,float(abs(target-obs).max()))
    assert err<.00001 and angle<.00001,(err,angle)
    return {'maxGapMM':err*1000,'maxRotationEntryError':angle,'frames':len(o['frames'])}
def paths(parts,i=0):
    children=[j for j,p in enumerate(parts) if p['parent']==i]
    if not children:return [[i]]
    return [[i]+a for j in children for a in paths(parts,j)]
def make(data,export=None,progress=None):
    distance=data.get('distance',LEGACY_GOAL)
    h=data['history'];a=h[data['winner']];chain=[]
    while True:
        chain.append(a)
        if a['parent'] is None:break
        a=h[a['parent']]
    chain.reverse();assert len(chain)==data['generations']
    extra=sorted((z for z in h if z['added']),key=lambda z:-z['score'])
    examples=extra[:1]
    if data['seed']==41 and data['terrain']=='flat' and data['surface']=='concrete':examples.extend([h[17],h[25]])
    catalog=[];clips=[];seen={};proof=[]
    for n,z in enumerate(chain+examples):
        if progress:progress(n,len(chain+examples))
        if n and n<len(chain):assert z['parent']==chain[n-1]['id']
        key=json.dumps(z['genome'],sort_keys=True)
        label={k:z[k] for k in ('id','generation','number','parent','mutations')}
        if key not in seen:
            result=trial(z['genome'],data['terrain'],data['surface'],True,data['extended'],distance=distance)
            for k in ('status','parts','x','y','nu','seconds','energy','startCount','added','events'):
                assert z[k]==result[k],(k,z['id'])
            test=audit(result)
            if export:
                for j,(t,r) in enumerate(result['models']):
                    import xml.etree.ElementTree as ET
                    root=ET.fromstring(r.xml)
                    b=root.find('worldbody/body')
                    b.set('pos',' '.join(map(str,r.initial[:3])))
                    b.set('quat',' '.join(map(str,r.initial[3:7])))
                    ET.indent(root)
                    (export/f"body-{z['id']}-{j}.xml").write_text(ET.tostring(root,encoding='unicode'))
                proof.append(dict(test,id=z['id'],branches=branches(z['parts']),paths=paths(z['parts']),nu=z['nu'],joints=z['nj']))
            result.pop('models')
            seen[key]=len(clips);clips.append(result)
        label.update(clip=seen[key],changed=bool(n and n<len(chain) and signature(chain[n-1]['parts'])!=signature(z['parts'])),
             finishes=sum(j['status']=='finish' for j in h[(z['generation']-1)*32:z['generation']*32]))
        catalog.append(label)
    if export:(export/'audit.json').write_text(json.dumps(dict(proof=proof,entries=catalog),indent=2))
    return dict(distance=distance,catalog=catalog,clips=clips,count=len(chain),terrain=data['terrain'],surface=data['surface'],
        seed=data['seed'],unique=data['unique'],kit=PARTS,extended=data['extended'])
def pack(data):
    return gzip.compress(json.dumps(data,separators=(',',':'),allow_nan=False).encode(),compresslevel=5,mtime=0)
def emit(file,out,proof):
    data=load(file);key=data['terrain']+'-'+data['surface']
    proof=proof/key;proof.mkdir(exist_ok=True,parents=True)
    obj=make(data,proof);compressed=pack(obj)
    (out/(key+'.js')).write_text("window.experimentData('"+key+"','"+base64.b64encode(compressed).decode()+"');")
    print(key,len(compressed),len(obj['clips']),flush=True)
if __name__=='__main__':
    import sys
    out=HOME/'web'/'replays';out.mkdir(exist_ok=True)
    for file in sorted((HOME/'runs').glob('*.json.gz')):
        if len(sys.argv)==1 or file.name.split('.')[0] in sys.argv[1:]:
            emit(file,out,HOME/'proof')

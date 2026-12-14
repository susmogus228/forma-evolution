"""One atomic SQLite commit per generation; no lifetime-sized Python history."""
import json,secrets,sqlite3,time,zlib,shutil
from pathlib import Path
from contextlib import closing,contextmanager
from functools import lru_cache
from selection import POP,initial,summary,GOAL,record_of
from playback import audit,pack
from growth import PARTS
from trial import trial,LEGACY_GOAL

def encode(a):return zlib.compress(json.dumps(a,separators=(',',':'),allow_nan=False).encode(),4)
def decode(b):return json.loads(zlib.decompress(b))
def metadata(row):
    meta=dict(row)
    meta['distance']=decode(meta.pop('checkpoint')).get('distance',LEGACY_GOAL)
    return meta

class Archive:
    def __init__(self,folder):
        self.folder=Path(folder);self.folder.mkdir(parents=True,exist_ok=True)
        self.path=self.folder/'generations.sqlite3'
        with self.connect() as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript("""
            CREATE TABLE IF NOT EXISTS sessions(
                run TEXT PRIMARY KEY, seed INTEGER, terrain TEXT, surface TEXT,
                generation INTEGER, stamp INTEGER, checkpoint BLOB);
            CREATE TABLE IF NOT EXISTS records(
                run TEXT, generation INTEGER, stats TEXT NOT NULL, sample BLOB NOT NULL,
                PRIMARY KEY (run,generation)) WITHOUT ROWID;
            """)
    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path,timeout=10)) as c:
            c.row_factory=sqlite3.Row
            with c:yield c
    def create(self,terrain,surface,seed=None):
        if seed is None:seed=1000+secrets.randbelow(999000)
        run=secrets.token_hex(8)
        with self.connect() as c:
            c.execute('INSERT INTO sessions VALUES (?,?,?,?,?,?,?)',
                (run,seed,terrain,surface,0,time.time_ns(),encode(initial(seed))))
        return run
    def select(self,run):
        with self.connect() as c:
            if not c.execute('UPDATE sessions SET stamp=? WHERE run=?',(time.time_ns(),run)).rowcount:
                raise KeyError(run)
    def sessions(self):
        with self.connect() as c:
            return [metadata(z) for z in c.execute('SELECT run,seed,terrain,surface,generation,checkpoint FROM sessions ORDER BY stamp DESC')]
    def current(self,run):
        with self.connect() as c:
            meta=c.execute('SELECT run,seed,terrain,surface,generation,checkpoint FROM sessions WHERE run=?',(run,)).fetchone()
            if meta is None:raise KeyError(run)
            rows=[json.loads(z[0]) for z in c.execute(
                'SELECT stats FROM records WHERE run=? ORDER BY generation DESC LIMIT 48',(run,))]
        return dict(metadata(meta),recent=rows[::-1],population=POP,first=1)
    def checkpoint(self,run):
        with self.connect() as c:
            z=c.execute('SELECT checkpoint FROM sessions WHERE run=?',(run,)).fetchone()
            if z is None:raise KeyError(run)
            state=decode(z[0])
            if state.get('distance')==GOAL and state['generation'] and 'champion' not in state:
                best=c.execute("SELECT sample FROM records WHERE run=? ORDER BY json_extract(stats,'$.score') DESC,generation LIMIT 1",(run,)).fetchone()
                state['champion']=record_of(decode(best[0])['samples'][0])
            return state
    def commit(self,run,new,row,top):
        n=new['generation']
        if len(row)!=POP or top[0]['generation']!=n:raise ValueError('Partial generation')
        if shutil.disk_usage(self.folder).free<512*1024**2:raise OSError('Free space below 512 MiB')
        stats=summary(row,top)
        samples=[top[0]]
        example=max((z for z in row if z['added'] and z['id']!=top[0]['id']),key=lambda z:z['score'],default=None)
        if example:samples.append(example)
        # Persist all evaluated genotypes, parent links, scores and bills; reconstruct frames on request.
        evidence={'samples':samples,'parents':[z['id'] for z in top],
             'population':[{k:z[k] for k in ('id','genome','parent','mutations','x','y','status','seconds',
                'energy','bill','score','peakX','motion')} for z in row]}
        if 'selection' in new:
            evidence['selection']=new['selection']
            for p,z in zip(evidence['population'],row):
                p.update(progress=z['progress'],family=z['family'])
            stats.update(plateau=new['plateau'],fresh=new['selection']['fresh'],
                         penalty=top[0]['progress']['penalty'],bestGeneration=new['champion']['generation'])
        if any('draw' in z for z in row):
            evidence['draws']={str(z['id']):z['draw'] for z in row if 'draw' in z}
        check=encode(new);blob=encode(evidence)
        with self.connect() as c:
            cursor=c.execute('UPDATE sessions SET generation=?,stamp=?,checkpoint=? WHERE run=? AND generation=?',
                (n,time.time_ns(),check,run,n-1))
            if cursor.rowcount!=1:raise RuntimeError('Session advanced by another process')
            c.execute('INSERT INTO records VALUES (?,?,?,?)',(run,n,json.dumps(stats,allow_nan=False),blob))
        return stats
    def sample(self,run,n):
        with self.connect() as c:
            z=c.execute('SELECT stats,sample FROM records WHERE run=? AND generation=?',(run,n)).fetchone()
            if z is None:raise KeyError(n)
            return json.loads(z[0]),decode(z[1])
    @lru_cache(maxsize=4)
    def result(self,run,n):
        status=self.current(run);stats,batch=self.sample(run,n)
        catalog=[];clips=[]
        for z in batch['samples']:
            o=trial(z['genome'],status['terrain'],status['surface'],record=True,distance=status['distance'],track='progress' in z)
            if o.get('progress')!=z.get('progress'):raise ValueError('Incompatible replay: progress')
            for key in ('status','parts','seconds','startCount','motion','events','energy','x','y'):
                if z[key]!=o[key]:raise ValueError('Incompatible replay: '+key)
            audit(o);o.pop('models');o['score']=z['score']
            label={k:z[k] for k in ('id','generation','number','parent','mutations')}
            catalog.append(dict(label,clip=len(clips),finishes=stats['finishes'],changed=False))
            clips.append(o)
        return pack(dict(live=True,distance=status['distance'],seed=status['seed'],terrain=status['terrain'],surface=status['surface'],
             population=POP,kit=PARTS,catalog=catalog,clips=clips,count=1,extended=True))

"""Regression. The four identical blocked parents on ridges must not displace alternatives."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evolve import HOME,load
d=load(HOME/'runs/ridges-concrete.json.gz')
row=d['history'][15*32:16*32]
try:from selection import parents,shape
except ImportError:
    def parents(row):return sorted(row,key=lambda x:-x['score'])[:4]
    def shape(z):return str(z['parts'])
elite=parents(row)
print('ridges-concrete',len(set(map(shape,elite))),len(set(map(shape,row))))
assert len(set(map(shape,elite)))==min(4,len(set(map(shape,row))))
assert max(row,key=lambda p:p['score'])==elite[0]
"""Verify scoring and archived replays at either finish line."""
import json,sys,unittest
from pathlib import Path
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D))
from trial import GOAL,LIMIT,STEP,trial
from selection import fitness,parents,initial

class DistanceTests(unittest.TestCase):
    def test_finish_before_energy_or_progress(self):
        self.assertEqual(GOAL,10.)
        self.assertEqual(initial(41)['distance'],10.)
        fast=dict(status='finish',seconds=10.,energy=2.)
        slow=dict(status='finish',seconds=10.+STEP,energy=400.)
        self.assertGreater(fitness(fast),fitness(slow))
        self.assertEqual(fitness(fast),fitness(dict(fast,energy=400.)))
        self.assertLess(fitness(fast,2.),fitness(slow,2.))
        near=dict(status='energy',x=9.99,peakX=9.99,peakTime=9.,y=0.)
        self.assertGreater(fitness(dict(fast,seconds=LIMIT)),fitness(near))
        self.assertGreater(fitness(near),fitness(dict(near,x=2.1,peakX=2.1)))
    def test_draw_only_on_tie(self):
        row=[dict(score=90.,id=i,draw=d,generation=1,parts=[]) for i,d in enumerate([3,2,0,1])]
        self.assertEqual(parents(row)[0]['id'],2)
        row[1]['score']+=STEP
        self.assertEqual(parents(row)[0]['id'],1)
    def test_old_and_new_race(self):
        # A real archived genome with a fixed steering input isolates the finish trigger.
        g=json.loads((D/'examples/steering-control.json').read_text(encoding='utf-8'))
        g=dict(g,steering=0.)
        old=trial(g,'flat','rubber',record=True,distance=2.)
        new=trial(g,'flat','rubber',record=True)
        self.assertEqual(old['status'],'finish')
        self.assertEqual(new['status'],'finish')
        self.assertGreaterEqual(new['x'],10.)
        self.assertLess(old['x'],10.)
        self.assertLess(old['seconds'],new['seconds'])
        self.assertLess(new['seconds'],LIMIT)
        self.assertTrue(all(f[3]<10. for f in new['frames'][:-1]))
        self.assertEqual(old['frames'][0],new['frames'][0])
        self.assertAlmostEqual(sum(new['bill'].values())+new['energy'],560.)
        print('Control only, fixed steering:',old['seconds'],new['seconds'],new['x'])
if __name__=='__main__':unittest.main()

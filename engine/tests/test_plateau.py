"""Selection feedback without changing the physical budget or giving the policy GPS."""
import sys,unittest
from pathlib import Path
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D))
from selection import fitness

def outcome(fee):
    return dict(status='energy',peakX=3.,peakTime=5.,x=3.,y=0.,seconds=15.,energy=0.,
                progress={'penalty':fee})

class Feedback(unittest.TestCase):
    def test_stuck_costs_points(self):
        self.assertLess(fitness(outcome(.3)),fitness(outcome(0.)))
    def test_time_wins(self):
        self.assertGreater(fitness(dict(outcome(1.),status='finish',seconds=8.)),
                           fitness(dict(outcome(0.),status='finish',seconds=8.02)))
    def test_refund_only_for_new_ground(self):
        from progress import Progress
        m=Progress(.02)
        for i in range(100):m.advance(0.)
        self.assertEqual(m.result(0,False)['penalty'],0)
        for i in range(100):m.advance(0.,installing=True)
        self.assertEqual(m.result(0,False)['penalty'],0)
        for i in range(150):m.advance(-.1 if i%2 else 0)
        stuck=m.result(0,False)
        self.assertGreater(stuck['repeats'],0)
        self.assertEqual(stuck['refund'],0)
        m.advance(.15)
        self.assertAlmostEqual(m.result(.15,False)['penalty'],stuck['penalty']/2)
        self.assertEqual(m.result(.15,True)['penalty'],0)
        m=Progress(.02)
        for i in range(700):m.advance(i*.001)
        self.assertEqual(m.result(.7,False)['penalty'],0)
    def test_families_and_restart(self):
        import random
        from selection import initial,breed
        s=initial(41)
        top=[dict(id=i,genome=g,generation=213,x=3.,family=i//2)
            for i,(g,_,_) in enumerate(s['cohort'][:4])]
        for stale,last,held,fresh in [(14,0,16,0),(15,0,4,0),(30,0,4,8),(31,30,4,0),(45,30,4,8)]:
            kids,families,plan=breed(top,random.Random(4),stale,True,last)
            self.assertEqual(len(kids),32)
            self.assertEqual(len(families),32)
            self.assertEqual(sum(p in (0,1) for _,p,_ in kids),held)
            self.assertEqual(sum(p is None for _,p,_ in kids),fresh)
            self.assertEqual(kids[0][0],top[0]['genome'])
            self.assertEqual((kids,families,plan),breed(top,random.Random(4),stale,True,last))
if __name__=='__main__':unittest.main()

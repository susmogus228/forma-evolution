"""Physical contact checks with a fixed two-wheel bench, independent of run archives."""
from pathlib import Path
import sys
import unittest

import mujoco as mj
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rig import DT, Rig, make_xml


BENCH = [
    dict(kind='Core', parent=-1, port='', slot=None, roll=0, count=1),
    dict(kind='Motor', parent=0, port='OUT_PY', slot=4, roll=180, count=2),
    dict(kind='Motor', parent=0, port='OUT_NY', slot=1, roll=180, count=2),
    dict(kind='Wheel', parent=2, port='OUT', slot=0, roll=180, count=1),
    dict(kind='Wheel', parent=1, port='OUT', slot=0, roll=270, count=1),
]


class TreadTests(unittest.TestCase):
    def test_default_and_idle(self):
        args = (BENCH, 'flat', 'ice', 9.5)
        old, new = Rig(*args), Rig(*args, tread=True)
        self.assertEqual(old.xml, make_xml(*args, tread=False))
        self.assertEqual(old.m.npair, 0)
        self.assertAlmostEqual(new.idle - old.idle, .08 * 2)
        np.testing.assert_array_equal(old.m.body_mass, new.m.body_mass)
        np.testing.assert_array_equal(old.m.geom_friction, new.m.geom_friction)
        mj.mj_step(old.m, old.d, nstep=20)
        self.assertGreater(old.d.ncon, 0)
        for c in old.d.contact:
            self.assertEqual(c.dim, 3)
            self.assertEqual(c.friction[0], .055)

    def test_no_wheels(self):
        args = (BENCH[:1], 'slope', 'ice', 11.)
        plain, flagged = Rig(*args), Rig(*args, tread=True)
        self.assertEqual(plain.xml, flagged.xml)
        self.assertEqual(plain.idle, flagged.idle)

    def test_pairs_placed_only_on_tires(self):
        for surface, mu in [('concrete', .92), ('rubber', 1.48), ('ice', .18)]:
            with self.subTest(surface=surface):
                r = Rig(BENCH, 'ridges', surface, 9.5, tread=True)
                m, d = r.m, r.d
                # Plane and every ridge, outer tread only. Hubs keep default contacts.
                self.assertEqual(m.npair, 2 * 43)
                self.assertEqual(set(r.which[m.pair_geom2]), {3, 4})
                np.testing.assert_array_equal(r.which[m.pair_geom1], -1)
                np.testing.assert_allclose(m.geom_size[m.pair_geom2, 0], .09)
                np.testing.assert_allclose(m.pair_friction[:, :2], mu)
                np.testing.assert_allclose(m.pair_friction[:, 3:], .0012)
                mj.mj_step(m, d, nstep=20)
                for ground in (0, 1):
                    if ground:
                        # Move the settled bench to the top of the first step.
                        d.qpos[0] = 1.9
                        d.qpos[2] += .035
                        mj.mj_forward(m, d)
                    self.assertGreater(d.ncon, 0)
                    for c in d.contact:
                        self.assertIn(ground, c.geom)
                        self.assertEqual(c.dim, 6)
                        self.assertEqual(c.friction[0], mu)

    def test_core_hit_on_icy_ridge(self):
        r = Rig(BENCH, 'ridges', 'ice', 9.5, tread=True)
        # Core extends 130 mm ahead of the axle, past the 90 mm tire.
        r.d.qpos[0] = 1.845 - .130 + .001
        mj.mj_forward(r.m, r.d)
        self.assertGreater(r.d.ncon, 0)
        for c in r.d.contact:
            self.assertEqual(set(r.which[c.geom]), {-1, 0})
            self.assertEqual(c.dim, 3)
            self.assertEqual(c.friction[0], .055)

    def test_icy_hill_with_identical_drive(self):
        for tread in (False, True):
            r = Rig(BENCH, 'slope', 'ice', 9.5, tread=tread)
            r.d.ctrl[:] = (14., -14.)
            mj.mj_step(r.m, r.d, nstep=round(4 / DT))
            self.assertLess(abs(r.d.qpos[1]), 1.)
            if tread:
                self.assertGreater(r.d.qpos[0], 2.)
            else:
                self.assertLess(r.d.qpos[0], -2.)


if __name__ == '__main__':
    unittest.main()

r"""Run from engine: ..\.venv\Scripts\python.exe -B tests/test_adaptive.py"""
import gzip
import json
import random
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adaptive import LocalControl, adjust
from growth import PARTS, seed_genome
from logic.rules import Denied
from playback import audit
from trial import trial


def pilot(key, index=None):
    with gzip.open(ROOT / 'runs' / (key + '.json.gz'), 'rt', encoding='utf8') as f:
        results = json.load(f)
    return results['history'][results['winner'] if index is None else index]


def motor():
    controller = LocalControl()
    controller.configure(['Motor'], [1.7], 25)
    return controller


def window(c, speed, force, obs=None):
    for _ in range(25):
        c.sample([10], [force], [speed], abs(force * speed) * .02 / .72)
    return c.decide(obs or {})


class LocalTests(unittest.TestCase):
    def test_stall_reverses_then_retries_and_compares(self):
        c = motor()
        info = window(c, .01, 1.7)
        self.assertEqual((info['reason'], info['mode']), ('stall', 'reverse'))
        self.assertLess(adjust([('Motor', 1, 0, 10)], c.mode)[2], 0)
        self.assertEqual(window(c, -3, .8)['mode'], 'push')
        self.assertEqual(window(c, 8, .5)['reason'], 'better')
        self.assertEqual(c.incumbent, 'push')
        self.assertEqual(motor().mode, 'base')

    def test_unloaded_shaft_is_ambiguous(self):
        c = motor()
        self.assertEqual(window(c, 10, .1)['mode'], 'base')
        self.assertEqual(window(c, 10, .1)['mode'], 'grip')
        self.assertEqual(window(c, 0, .1)['reason'], 'restore')
        c = motor()
        for _ in range(3):
            self.assertEqual(window(c, 10, .1, {'pressure': .9})['mode'], 'base')

    def test_initial_acceleration_is_not_a_stall(self):
        c = motor()
        for i in range(25):
            c.sample([10], [1.7], [4 if i >= 20 else .01], .01)
        self.assertFalse(c.decide({})['changed'])

    def test_no_drives(self):
        c = LocalControl()
        c.configure([], [], 25)
        self.assertEqual(c.decide({})['reason'], 'idle')
        self.assertTrue(c.wants_growth(1, -3, 0, 0))
        self.assertFalse(c.wants_growth(8, 1, 2, 0))
        self.assertEqual(c.changes, 0)


class SimulationTests(unittest.TestCase):
    def ledger(self, result):
        self.assertAlmostEqual(sum(result['bill'].values()) + result['energy'], 560, places=6)
        self.assertGreaterEqual(result['energy'], 0)
        self.assertEqual(len(result['parts']), result['startCount'] + result['adds'])
        self.assertLessEqual(result['adds'], 2)
        self.assertGreaterEqual(result['peakX'], max(result['x'], 0.))
        self.assertLessEqual(result['peakTime'], result['seconds'])

    def test_pilot_reproducible(self):
        for key in ('ridges-concrete', 'flat-concrete', 'slope-ice'):
            w = pilot(key)
            old = trial(w['genome'], *key.split('-'), distance=2.)
            for name in ('x','y','seconds','score','bill','events','parts','energy','status'):
                self.assertEqual(old[name], w[name], (key, name))

    def test_reaction_in_recorded_body(self):
        genome = dict(pilot('ridges-concrete')['genome'], adaptive=True)
        result = trial(genome, 'ridges', 'concrete', record=True, limit=6)
        self.ledger(result)
        self.assertTrue(result['motion'])
        self.assertEqual(result['motion'], sum(row['changed'] for row in result['updates'].values()))
        self.assertTrue(any(row['reason']=='stall' for row in result['updates'].values()))
        self.assertTrue(all(not row['signals'] for row in result['updates'].values()))
        self.assertEqual(result['updates'][0]['samples'], 0)
        self.assertEqual(result['updates'][1]['samples'], 25)
        self.assertGreater(result['updates'][1]['work'], 0)
        second = trial(genome, 'ridges', 'concrete', limit=6)
        for k in second:
            self.assertEqual(second[k], result[k], k)
        audit(result)

    def test_growth_twice_and_interruption(self):
        genome = dict(pilot('ridges-rubber')['genome'], adaptive=True)
        result = trial(genome, 'ridges', 'rubber', record=True, limit=8)
        self.ledger(result)
        self.assertEqual(result['adds'], 2)
        self.assertEqual(len(result['models']), 3)
        fees = sum(row['options'][0]['cost'] + row['transfer']
                   for row in result['events'] if row['result'] == 'add')
        self.assertAlmostEqual(fees, result['bill']['growth'])
        self.assertLess(audit(result)['maxGapMM'], .01)
        early = trial(genome, 'ridges', 'rubber', limit=2.)
        self.ledger(early)
        self.assertEqual(early['events'][-1]['result'], 'interrupted')
        self.assertEqual(early['bill']['growth'], 1)
        # Denial during the tentative install must not mutate the live body.
        with patch('trial.install', side_effect=Denied('blocked')):
            denied = trial(genome, 'ridges', 'rubber', limit=3.)
        self.ledger(denied)
        self.assertEqual(denied['events'][-1]['result'], 'blocked')
        self.assertEqual((denied['bill']['growth'], denied['adds']), (1, 0))

    def test_passive_control(self):
        g = dict(pilot('flat-concrete')['genome'], adaptive=True)
        out = trial(g, passive=True, limit=2.)
        self.ledger(out)
        self.assertEqual((out['motion'], out['bill']['work'], out['adds']), (0, 0, 0))
        self.assertLess(abs(out['x']), .001)

    def test_tread_is_paid(self):
        g = dict(pilot('ridges-concrete')['genome'], adaptive=True, tread=True)
        out = trial(g, limit=.4)
        self.ledger(out)
        parts = [p['kind'] for p in out['parts']]
        self.assertGreater(parts.count('Wheel'), 0)
        self.assertEqual(out['bill']['birth'], sum(PARTS[k]['build'] for k in parts[1:]) + 4*parts.count('Wheel'))
        self.assertAlmostEqual(out['bill']['idle'], .4*(sum(PARTS[k]['idle'] for k in parts) + .08*parts.count('Wheel')))

    def test_refund_includes_unmounted_tread(self):
        g = dict(pilot('ridges-concrete')['genome'], adaptive=True, tread=True)
        parts = trial(g, limit=0)['parts']
        cut = next(i for i, p in enumerate(parts) if p['kind'] == 'Wheel')
        # Inject a rejected socket at the first tire. Only the probe is paid.
        with patch('trial.Rig.collision', side_effect=[(cut, 0), None]):
            result = trial(g, limit=0)
        self.ledger(result)
        self.assertEqual(result['parts'], parts[:cut])
        self.assertEqual(result['bill']['birth'], 1 + sum(PARTS[p['kind']]['build'] for p in parts[1:cut]))

    def test_late_tread_is_paid_once(self):
        rng = random.Random(73)
        for _ in range(56):
            genome = seed_genome(rng)
            genome.update(adaptive=True, growth=rng.uniform(-.1, .9), tread=True)
        out = trial(genome, record=True, limit=4)
        self.ledger(out)
        self.assertEqual(out['parts'][-1]['kind'], 'Wheel')
        self.assertEqual(out['adds'], 1)
        event = next(e for e in out['events'] if e['result'] == 'add')
        self.assertAlmostEqual(out['bill']['growth'], PARTS['Wheel']['build'] + 4 + event['transfer'])
        self.assertTrue(all(r.tread for _, r in out['models']))
        audit(out)


if __name__ == '__main__':
    unittest.main(verbosity=2)

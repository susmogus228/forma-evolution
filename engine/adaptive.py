"""Short-lived actuator feedback, with no access to a rig or world coordinates."""
import math
import numpy as np


# Multipliers on oscillator frequency, motor setpoint and joint excursion.
# All commands still pass through the original actuator and energy limits.
MODES = {
    'base': (1., 1., 1.),
    'grip': (.74, .56, .72),
    'push': (1.22, 1.55, 1.22),
    'reverse': (.84, -.70, -.82),
    'sync': (.86, .93, .9),
}


class LocalControl:
    """One controller per lifetime. A probe is judged on local delivery only.

    A free-running shaft is evidence of low resistance, not a measurement
    of wheel slip. Unloaded spinning and smooth cruising can look alike.
    """
    def __init__(self):
        self.mode = 'base'
        self.incumbent = 'base'
        self.changes = self.retries = self.poor = self.cooldown = 0
        self.estimates = {}
        self.reference = None
        self.reason = 'start'

    def configure(self, kinds, limits, samples):
        self.motor = np.array([k == 'Motor' for k in kinds], dtype=bool)
        self.limits = np.asarray(limits, dtype=float).copy()
        self.reference_rate = np.array([{'Servo': 4., 'Gripper': 1., 'Slider': .16,
                                         'Motor': 1.}[k] for k in kinds])
        self.stats = np.empty((samples, 3, len(kinds)))
        self.used = 0
        self.work = 0.
        # Never compare a partial window from a new body with the old one.
        self.reference = None
        self.incumbent = 'base' if self.mode == 'reverse' else self.mode
        self.estimates.clear()
        self.poor = self.cooldown = 0

    def sample(self, command, force, speed, cost):
        row = self.stats[self.used]
        row[0], row[1], row[2] = command, force, speed
        self.work += float(cost)
        self.used += 1

    def _measure(self, obs):
        command, force, speed = self.stats[:self.used].transpose(1, 0, 2)
        effort = np.abs(force).mean(0) / self.limits
        demand = np.abs(command).mean(0)
        target = np.where(self.motor, np.maximum(demand, 1.), self.reference_rate)
        rate = np.abs(speed).mean(0) / target
        # Opposing shaft motion must not be mistaken for following a motor
        # setpoint. Position-controlled joints can travel in either direction.
        rate[self.motor] = ((speed * np.sign(command)).mean(0) / target)[self.motor]
        rate = np.clip(rate, 0., 1.5)
        stalled = (rate < .19) & (effort > .48)
        # Heavy starts can look like blockage in an averaged window. A shaft
        # already accelerating out of the stall band needs no reverse pulse.
        tail = np.abs(speed[-5:]).mean(0) / target
        stalled &= (~self.motor | (tail < .22))
        unloaded = self.motor & (demand > 2.) & (rate > .88) & (effort < .085)
        rotation = abs(obs.get('gyro', 0.))
        impact = abs(obs.get('accel', 0.))
        contact = max(obs.get('touch', 0), obs.get('pressure', 0.))
        if np.any(stalled):
            issue = 'stall'
        elif unloaded.mean() >= .5 and contact < .65:
            issue = 'slip'
        elif rotation > .83 or np.ptp(rate) > .72 and np.ptp(effort) > .35:
            issue = 'imbalance'
        else:
            issue = None
        # Reward actuation with resistance, not mere RPM. Charge for work and
        # for disturbances only when a corresponding real sensor is present.
        delivery = np.minimum(1., rate) * np.minimum(1., effort / .18)
        cost = self.work / (self.used * len(rate))
        value = float(delivery.mean()) / (1 + cost) - .2 * rotation - .09 * impact
        return issue, float(effort.mean()), float(rate.mean()), value

    def _select(self, issue, value):
        if self.mode == 'reverse':
            # A retreat lasts one window. Never learn to keep reversing just
            # because unloaded backward speed happened to look efficient.
            return 'push', 'retry'
        if self.reference is not None:
            better = value > self.reference + .035
            self.reference = None
            self.cooldown = 2
            if better:
                self.incumbent = self.mode
                return self.mode, 'better'
            return self.incumbent, 'restore'
        if self.cooldown:
            self.cooldown -= 1
            return self.mode, 'steady'
        if not issue or (issue == 'slip' and self.poor < 2):
            return self.mode, 'steady'
        options = {'stall': ('reverse', 'sync', 'push'), 'slip': ('grip', 'sync'),
                   'imbalance': ('sync', 'grip')}[issue]
        if len(self.motor) < 2:
            options = tuple(k for k in options if k != 'sync') + ('base',)
        options = [k for k in options if k != self.mode]
        if not options:
            return self.mode, 'steady'
        choice = options[self.retries % len(options)]
        self.retries += 1
        self.reference = value
        return choice, issue

    def decide(self, obs):
        previous = self.mode
        load = rate = value = None
        issue = None
        if not len(self.motor):
            self.reason = 'idle'
        elif self.used >= len(self.stats) // 2:
            issue, load, rate, value = self._measure(obs)
            self.poor = self.poor + 1 if issue else 0
            if previous != 'reverse':
                self.estimates[previous] = .5 * (self.estimates.get(previous, value) + value)
            self.mode, self.reason = self._select(issue, value)
        elif previous == 'reverse':
            self.mode, self.reason = 'base', 'restore'
        else:
            self.reason = 'start'
        changed = previous != self.mode
        self.changes += int(changed)
        info = dict(mode=self.mode, measured=previous, reason=self.reason, issue=issue,
                    changed=changed, work=round(self.work, 5), samples=self.used,
                    load=None if load is None else round(load, 5),
                    rate=None if rate is None else round(rate, 5),
                    yieldLocal=None if value is None else round(value, 5),
                    estimates={k: round(v, 5) for k, v in self.estimates.items()})
        self.used = 0
        self.work = 0.
        return info

    def wants_growth(self, tick, previous, attempts, preference):
        if attempts >= 2 or tick - previous < 3 or tick < 1:
            return False
        # The genome still chooses the part and can decline every proposal.
        if not len(self.motor):
            return True
        return self.poor >= 2 or (not attempts and tick >= 3 and preference > .25)


def adjust(policy, mode):
    """Scale existing channels only. Synchronization never creates a motor."""
    tempo, drive, amplitude = MODES[mode]
    if mode != 'sync' or len(policy) < 2:
        return policy, tempo, drive, amplitude
    motors = [abs(turn) for k, _, _, turn in policy if k == 'Motor']
    mean = sum(motors) / max(1, len(motors))
    phase = policy[0][2]
    synced = [(kind, s, phase, math.copysign(mean, turn) if turn else 0.)
              for kind, s, _, turn in policy]
    return synced, tempo, drive, amplitude

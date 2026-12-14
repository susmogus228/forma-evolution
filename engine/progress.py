"""External race measurements. None of these values are observations for the animal."""

class Progress:
    def __init__(self,dt):
        self.dt=dt
        self.grace=round(2/dt)
        self.window=round(.5/dt)
        self.anchor=self.peak=0.
        self.quiet=self.stuck=self.repeat=0
        self.charges=[]
        self.active=None

    def advance(self,x,installing=False):
        self.peak=max(self.peak,x)
        # Going back and forth below a previous personal best does not reset the timer.
        if x>=self.anchor+.02-1e-9:
            self.anchor=x
            self.quiet=0
            self.active=None
            return
        if installing:return
        self.quiet+=1
        if self.quiet<=self.grace:return
        self.stuck+=1
        if self.active is None:
            self.active=[self.peak,0.]
            self.charges.append(self.active)
        # Penalize repeated unproductive windows. Cosmetic mode switches never clear them.
        windows=(self.quiet-self.grace-1)//self.window
        self.repeat=max(self.repeat,windows)
        self.active[1]+=self.dt*(.06+.02*min(windows,4))

    def result(self,x,finished):
        total=sum(c for _,c in self.charges)
        # Recovery must survive to the end. A refund can never exceed its own charge.
        earned=sum(c for old,c in self.charges if x>=old+.10-1e-9)
        fee=min(.85,total)
        refund=.5*fee*earned/total if total else 0.
        return dict(stalled=round(self.stuck*self.dt,3),repeats=self.repeat,episodes=len(self.charges),
                    charge=round(fee,6),refund=round(refund,6),
                    penalty=0. if finished else round(fee-refund,6))

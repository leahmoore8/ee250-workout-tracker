"""Explicit set boundaries; counts only inside a user-started set."""
from detect_reps import RepDetector
class ManualWorkout:
    def __init__(self,config):
        self.config=config;self.detector=RepDetector();self.sets=[];self.active=None
        self.ended=False;self.rest_since=None;self.t=0;self.filtered=0
    def command(self,action):
        if action=='start_set':
            if self.active is not None:raise ValueError('Set already active')
            if self.ended:self.sets=[];self.ended=False
            self.active=dict(number=len(self.sets)+1,reps=0,confirmed_s=self.t,status='active')
            self.rest_since=None;self.detector=RepDetector()
        elif action in ('end_set','end_workout'):
            if self.active is not None:
                self.active.update(status='complete',end_s=self.t,end_confirmed_s=self.t)
                self.sets.append(self.active);self.active=None;self.rest_since=self.t
            elif action=='end_set':raise ValueError('No active set')
            if action=='end_workout':self.ended=True
            self.detector=RepDetector()
        else:raise ValueError('Unknown workout command')
    def update(self,t,value):
        self.t=t
        self.filtered,event=self.detector.update(t,value)
        if self.active is not None and event:self.active['reps']+=1
        return self.snapshot()
    def snapshot(self):
        last=self.active or (self.sets[-1] if self.sets else {})
        return dict(t=self.t,filtered=self.filtered,state='WORKOUT COMPLETE' if self.ended else 'EXERCISING' if self.active else 'RESTING' if self.sets else 'READY',
            rest_s=0 if self.rest_since is None or self.ended else self.t-self.rest_since,
            reps=last.get('reps',0),set_number=last.get('number',0),completed_sets=len(self.sets),
            total_reps=sum(s['reps'] for s in self.sets)+(self.active['reps'] if self.active else 0),
            sets=[dict(s) for s in self.sets],active=self.active is not None,ended=self.ended)

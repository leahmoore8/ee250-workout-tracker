"""User-gated workout session reusing the existing automatic set tracker."""
from track_workout import WorkoutTracker

class AutomaticWorkout:
    def __init__(self,config):
        self.config=config;self.tracker=WorkoutTracker(config)
        self.running=False;self.ended=False;self.t=0;self.row={}
    @property
    def active(self):return self.tracker.active
    def command(self,action):
        if action=='start_workout':
            if self.running:raise ValueError('Workout already running')
            self.tracker=WorkoutTracker(self.config);self.row={}
            self.running=True;self.ended=False
        elif action=='end_workout':
            if not self.running:raise ValueError('No workout running')
            if self.tracker.active is not None:
                self.tracker.active.update(status='complete',end_s=self.t,end_confirmed_s=self.t,ended_by='end_workout')
                self.tracker.sets.append(self.tracker.active);self.tracker.active=None
            self.running=False;self.ended=True
        else:raise ValueError('Use Start workout or End workout')
    def update(self,t,gx,gy,gz):
        self.t=t
        if self.running:self.row=self.tracker.update(t,gx,gy,gz)
        return self.snapshot()
    def snapshot(self):
        sets=[dict(s) for s in self.tracker.sets]
        last=self.tracker.active or (sets[-1] if sets else {})
        return dict(self.row,t=self.t,
            state=self.row.get('state','IDLE') if self.running else 'WORKOUT COMPLETE' if self.ended else 'READY',
            rest_s=self.row.get('rest_s',0) if self.running else 0,
            reps=last.get('reps',0),set_number=last.get('number',0),
            completed_sets=sum(s['status']=='complete' for s in sets),
            total_reps=sum(s['reps'] for s in sets)+(self.active['reps'] if self.active else 0),
            sets=sets,active=self.active is not None,running=self.running,ended=self.ended)

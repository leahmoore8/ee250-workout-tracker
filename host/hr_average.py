"""Presentation-only average; held estimates must never imply fresh measurements."""
from collections import deque
import math

class HRAverage:
    def __init__(self):
        self.points=deque()
        self.last_time=None
        self.value=None
        self.count=0

    def accept(self,t,result):
        bpm=result.get('bpm')
        if (result.get('status')!='candidate_unvalidated' or
            type(bpm) not in (int,float) or not math.isfinite(bpm) or not 40<=bpm<=180):
            return
        if self.last_time is not None and t<=self.last_time:return
        while self.points and t-self.points[0][0]>=10_000_000:self.points.popleft()
        self.points.append((t,bpm))
        self.last_time=t
        self.count=len(self.points)
        self.value=round(sum(p[1] for p in self.points)/self.count,1)

    def snapshot(self,t,current):
        age=None if self.last_time is None else max(0,(t-self.last_time)/1e6)
        held=self.value is not None and (current.get('status')!='candidate_unvalidated' or age>2)
        return dict(current,bpm=self.value,
                    status=('held_average' if held else 'averaged_unvalidated') if self.value is not None else current.get('status'),
                    signal_status=current.get('status'),instant_bpm=current.get('bpm'),
                    held=held,age_s=age,average_window_s=10,accepted_estimates=self.count,
                    validated=False,recovery_eligible=False)

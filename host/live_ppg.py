"""Trailing-window experimental HR. AI assistance: OpenAI Codex."""
from collections import deque
import numpy as np
from analyze_ppg import estimate

class LivePPG:
    def __init__(self,bias=(0,0,0)):
        self.bias=np.asarray(bias); self.imu=deque(maxlen=800); self.ppg=deque(maxlen=600)
        self.previous=None; self.last_eval=None
        self.result=dict(bpm=None,status='warming_up',validated=False)
    def invalidate(self,reason):
        self.ppg.clear(); self.previous=None; self.last_eval=None
        self.result=dict(bpm=None,status=reason,validated=False)
    def motion(self,t,values):
        a=np.asarray(values[:3]); g=np.asarray(values[3:])-self.bias
        self.imu.append((t,a,g))
        if np.linalg.norm(g)>12 or abs(np.linalg.norm(a)-1)>.15:
            self.result=dict(bpm=None,status='motion',validated=False)
    def sample(self,row):
        seq,t,red,ir,flags=row
        if self.previous and (seq!=self.previous[0]+1 or t<self.previous[1] or t-self.previous[1]>100000):
            self.invalidate('gap')
        self.previous=(seq,t); self.ppg.append(row)
        if flags or min(red,ir)<10000:
            self.result=dict(bpm=None,status='sensor_quality' if flags else 'no_contact_candidate',validated=False)
        if len(self.ppg)<600 or (self.last_eval is not None and t-self.last_eval<1000000): return
        self.last_eval=t
        d=np.asarray(self.ppg); m=[x for x in self.imu if d[0,1]<=x[0]<=t]
        times=np.asarray([x[0] for x in m])
        covered=len(m)>1 and times[0]-d[0,1]<=40000 and t-times[-1]<=40000 and np.max(np.diff(times))<=40000
        self.result=estimate(d[:,3],d[:,2],d[:,4],np.asarray([x[2] for x in m]) if covered else None,np.asarray([x[1] for x in m]) if covered else None)
    def snapshot(self,t):
        if self.previous is None or t-self.previous[1]>100000:
            return dict(bpm=None,status='ppg_unavailable',validated=False)
        return dict(self.result)

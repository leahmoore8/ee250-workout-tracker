"""Trailing-window experimental HR. AI assistance: OpenAI Codex."""
from collections import deque
import numpy as np
from ppg_windows import evaluate
from stationary_baseline import StationaryBaseline
from hr_average import HRAverage

class LivePPG:
    def __init__(self,bias=(0,0,0),accel_scale=1.0,policy="strict",stationary_baseline=False,average_display=False):
        self.average=HRAverage() if average_display else None
        self.policy=policy
        self.baseline=StationaryBaseline() if stationary_baseline else None
        if not np.isfinite(accel_scale) or accel_scale<=0:raise ValueError("Invalid acceleration scale")
        self.accel_scale=accel_scale
        self.bias=np.asarray(bias); self.imu=deque(maxlen=800); self.ppg=deque(maxlen=600)
        self.previous=None; self.last_eval=None; self.last_received=None
        self.result=dict(bpm=None,status='warming_up',validated=False)
    def invalidate(self,reason):
        self.ppg.clear(); self.previous=None; self.last_eval=None
        self.result=dict(bpm=None,status=reason,validated=False)
    def motion(self,t,values):
        a=np.asarray(values[:3])/self.accel_scale; g=np.asarray(values[3:])-self.bias
        if self.baseline is not None:
            corrected=self.baseline.update(t,a,g)
            if corrected is None:
                self.imu.clear();self.invalidate(self.baseline.status)
                return
            a=corrected
        self.imu.append((t,a,g))
        if np.linalg.norm(g)>12 or abs(np.linalg.norm(a)-1)>.15:
            self.result=dict(bpm=None,status='motion',validated=False)
    def sample(self,row):
        seq,t,red,ir,flags=row
        self.last_received=t
        if self.previous and (seq!=self.previous[0]+1 or t<self.previous[1] or t-self.previous[1]>100000):
            self.invalidate('gap')
        self.previous=(seq,t); self.ppg.append(row)
        if flags or min(red,ir)<10000:
            self.invalidate('sensor_quality' if flags else 'no_contact_candidate')
            self.previous=(seq,t)
            return
        if self.baseline is not None and self.baseline.status!='stationary_reference': return
        if len(self.ppg)<(300 if self.policy=='clean-tail' else 600) or (self.last_eval is not None and t-self.last_eval<1000000): return
        self.last_eval=t
        d=np.asarray(self.ppg); m=[x for x in self.imu if d[0,1]<=x[0]<=t]
        times=np.asarray([x[0] for x in m])
        covered=len(m)>1 and times[0]-d[0,1]<=40000 and t-times[-1]<=40000 and np.max(np.diff(times))<=40000
        self.result=evaluate(d,times,np.asarray([x[2] for x in m]),np.asarray([x[1] for x in m]),self.policy)
        if self.average:self.average.accept(t,self.result)
    def snapshot(self,t):
        if self.last_received is None or t-self.last_received>100000:
            current=dict(bpm=None,status='ppg_unavailable',validated=False)
        else:
            current=dict(self.result,**({'acceleration_reference':self.baseline.snapshot()} if self.baseline else {}))
        return self.average.snapshot(t,current) if self.average else current

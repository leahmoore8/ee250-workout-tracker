"""Per-pose stationary reference for PPG gating, not a full accelerometer calibration."""
from collections import deque
import numpy as np

class StationaryBaseline:
    def __init__(self):
        self.samples=deque(maxlen=251)
        self.reference=None
        self.status='calibrating_stationary'
        self.previous=None
    def update(self,t,a,g):
        a=np.asarray(a,dtype=float);g=np.asarray(g,dtype=float)
        norm=float(np.linalg.norm(a))
        if self.previous is not None and (t<=self.previous or t-self.previous>40000):
            self.reference=None;self.samples.clear()
        self.previous=t
        if not np.all(np.isfinite(a)) or not np.all(np.isfinite(g)) or not .8<=norm<=1.25:
            self.samples.clear();self.status='acceleration_out_of_range';return None
        if self.reference is not None:
            cosine=np.dot(a,self.reference)/(norm*np.linalg.norm(self.reference))
            if cosine<np.cos(np.deg2rad(15)):
                self.reference=None;self.samples.clear()
        if self.reference is None:
            self.status='calibrating_stationary'
            if np.linalg.norm(g)>30:
                self.samples.clear();return None
            self.samples.append((t,a.copy(),float(np.linalg.norm(g))))
            if len(self.samples)<251 or t-self.samples[0][0]<5000000:return None
            values=np.asarray([s[1] for s in self.samples])
            speeds=np.asarray([s[2] for s in self.samples])
            # Baseline estimation tolerates isolated gyro noise; PPG acceptance
            # still rejects every sample above the original 12 deg/s threshold.
            if np.median(speeds)>6 or np.percentile(speeds,95)>12:return None
            if np.max(np.std(values,axis=0))>.03 or np.std(np.linalg.norm(values,axis=1))>.02:
                return None
            self.reference=np.median(values,axis=0)
        self.status='stationary_reference'
        return a/np.linalg.norm(self.reference)
    def snapshot(self):
        return dict(method='stationary_pose_reference',status=self.status,
                    reference_g=None if self.reference is None else float(np.linalg.norm(self.reference)),
                    fully_calibrated=False)

"""Experimental clean-tail window selection, not relaxed motion thresholds.
AI assistance: OpenAI Codex. Keep strict policy available for comparison.
"""
import numpy as np
from analyze_ppg import estimate

def evaluate(d,times,gyro,accel,policy='strict'):
    d=np.asarray(d);times=np.asarray(times);gyro=np.asarray(gyro);accel=np.asarray(accel)
    covered=len(times)>1 and times[0]-d[0,1]<=40000 and d[-1,1]-times[-1]<=40000 and np.max(np.diff(times))<=40000
    if not covered:return dict(bpm=None,status='motion_unavailable',validated=False)
    if policy=='strict':return estimate(d[:,3],d[:,2],d[:,4],gyro,accel)
    if policy!='clean-tail':raise ValueError('Unknown PPG policy')
    bad=(np.linalg.norm(gyro,axis=1)>12)|(np.abs(np.linalg.norm(accel,axis=1)-1)>.15)
    # Discard all optical data through 0.5 s after the last measured movement.
    # Never filter across an excluded motion segment or fill it with invented samples.
    start=times[np.flatnonzero(bad)[-1]]+500000 if np.any(bad) else d[0,1]
    selected=d[d[:,1]>=start];keep=times>=start
    if len(selected)<300 or keep.sum()<2:
        return dict(bpm=None,status='motion' if np.any(bad) else 'insufficient_data',validated=False)
    result=estimate(selected[:,3],selected[:,2],selected[:,4],gyro[keep],accel[keep],min_seconds=6)
    return dict(result,window_seconds=round(len(selected)/50,2),window_policy='clean-tail')

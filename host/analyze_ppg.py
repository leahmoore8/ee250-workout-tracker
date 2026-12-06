#!/usr/bin/env python3
"""Offline experimental PPG estimator. Not validated on people; no readiness advice.
AI-assisted development: OpenAI Codex. Requires concurrent stationary IMU.
"""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from capture_ppg import parse_ppg


def estimate(ir, red, flags, gyro, accel, fs=50, min_seconds=12):
    """One 12-second window. Thresholds are provisional engineering heuristics."""
    result = dict(bpm=None, status='insufficient_data', validated=False)
    ir, red, flags = map(np.asarray, (ir, red, flags))
    if len(ir) < min_seconds*fs: return result
    if not all(np.all(np.isfinite(x)) for x in (ir, red, flags)):
        return dict(result, status='invalid_data')
    if np.any(flags) or np.any(ir >= 262143) or np.any(red >= 262143):
        return dict(result, status='sensor_quality')
    if np.median(ir) < 10000 or np.median(red) < 10000:
        return dict(result, status='no_contact_candidate')
    if gyro is None or accel is None:
        return dict(result, status='motion_unavailable')
    gyro, accel = np.asarray(gyro), np.asarray(accel)
    if len(gyro)<2 or not np.all(np.isfinite(gyro)) or not np.all(np.isfinite(accel)):
        return dict(result, status='motion_unavailable')
    bad=(np.linalg.norm(gyro,axis=1)>12)|(np.abs(np.linalg.norm(accel,axis=1)-1)>.15)
    result.update(motion_fraction=float(np.mean(bad)),max_gyro_dps=float(np.max(np.linalg.norm(gyro,axis=1))),max_accel_deviation_g=float(np.max(np.abs(np.linalg.norm(accel,axis=1)-1))))
    if np.any(bad):
        return dict(result, status='motion')
    def filter_signal(x):
        # Offline FFT band-pass; discard window edges before peak detection.
        f=np.fft.rfftfreq(len(x),1/fs)
        spectrum=np.fft.rfft(x-np.mean(x))
        spectrum[(f<.65)|(f>3.0)]=0
        return np.fft.irfft(spectrum,n=len(x))
    y=filter_signal(ir); z=filter_signal(red)
    if np.std(y)/np.median(ir)<.0005 or np.std(y)/np.median(ir)>.05:
        return dict(result,status='weak_or_unstable_signal')
    if np.std(z)==0 or np.corrcoef(y[fs:-fs],z[fs:-fs])[0,1]<.6:
        return dict(result,status='channel_disagreement')
    candidates=np.where((y[1:-1]>y[:-2])&(y[1:-1]>=y[2:]))[0]+1
    candidates=[i for i in candidates if fs<=i<len(y)-fs and y[i]>.25*np.std(y)]
    peaks=[]
    for i in candidates:
        if peaks and i-peaks[-1]<int(fs*.33):
            if y[i]>y[peaks[-1]]: peaks[-1]=i
        else: peaks.append(i)
    intervals=np.diff(peaks)/fs
    if len(intervals)<4: return dict(result,status='too_few_beats')
    bpm=60/np.median(intervals)
    if not 40<=bpm<=180 or np.std(intervals)/np.mean(intervals)>.15:
        return dict(result,status='irregular_signal')
    return dict(result,bpm=round(float(bpm),1),status='candidate_unvalidated')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,required=True)
    p.add_argument('--imu',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--gyro-bias',type=float,nargs=3,default=(0,0,0))
    p.add_argument('--ppg-policy',choices=('strict','clean-tail'),default='strict')
    p.add_argument('--accel-scale',type=float,default=1.0)
    a=p.parse_args()
    if not np.isfinite(a.accel_scale) or a.accel_scale<=0:p.error('Invalid acceleration scale')
    if a.output.exists(): p.error('Output exists; choose a new filename')
    with a.input.open() as f: rows=list(csv.DictReader(f))
    sources={r['source'] for r in rows}
    if len(sources)!=1 or not sources <= {'max30102','synthetic'}: p.error('Unknown/mixed source')
    d=np.asarray([parse_ppg('PPG1,'+','.join(r[k] for k in ('seq','read_us','red','ir','flags'))) for r in rows])
    if len(d)<600: p.error('Need at least 12 seconds of data')
    if np.any(np.diff(d[:,0])!=1) or np.any(np.diff(d[:,1])<0) or np.any(np.diff(d[:,1])>100000):
        p.error('Recording contains gaps/reset; cannot analyze')
    with a.imu.open() as f: motion=list(csv.DictReader(f))
    if not motion: p.error('Empty IMU recording')
    expected='synthetic' if 'synthetic' in sources else 'mpu6050'
    if any(r['source']!=expected for r in motion): p.error('PPG/IMU source mismatch')
    ts=np.asarray([int(r['t_us']) for r in motion])
    xyz=np.asarray([[float(r[k]) for k in ('ax_g','ay_g','az_g','gx_dps','gy_dps','gz_dps')] for r in motion])
    if np.any(np.diff(ts)<=0): p.error('IMU clock reset/order error')
    output=[]
    for end in range(600,len(d)+1,50):
        w=d[end-600:end]; mask=(ts>=w[0,1])&(ts<=w[-1,1]); t=ts[mask]; m=xyz[mask]
        covered=len(t)>1 and t[0]-w[0,1]<=40000 and w[-1,1]-t[-1]<=40000 and np.max(np.diff(t))<=40000
        from ppg_windows import evaluate
        value=evaluate(w,t,m[:,3:]-a.gyro_bias,m[:,:3]/a.accel_scale,a.ppg_policy)
        output.append(dict(read_us=int(w[-1,1]),**value))
    with a.output.open('x') as f: json.dump(dict(source=next(iter(sources)),prototype=True,ppg_policy=a.ppg_policy,accel_scale=a.accel_scale,gyro_bias=a.gyro_bias,windows=output),f,indent=2,allow_nan=False)
    print(f'Saved {len(output)} experimental windows to {a.output}. Unavailable BPM is null (--).')

if __name__=='__main__': main()

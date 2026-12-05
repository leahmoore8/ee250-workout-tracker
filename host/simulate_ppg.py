#!/usr/bin/env python3
"""Generate explicitly SYNTHETIC PPG/IMU fixtures; not sensor validation.
AI-assisted development: OpenAI Codex.
"""
import argparse
import csv
from pathlib import Path
import numpy as np
from capture_ppg import FIELDS
from plot_imu import CHANNELS

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args(); imu=a.output.with_name(a.output.stem+'_imu.csv')
    if a.output.exists() or imu.exists(): p.error('Output exists')
    a.output.parent.mkdir(parents=True,exist_ok=True)
    rng=np.random.default_rng(250)
    with a.output.open('x',newline='') as f, imu.open('x',newline='') as g:
        w=csv.writer(f); v=csv.writer(g); w.writerow(FIELDS); v.writerow(('source','seq','t_us')+CHANNELS)
        for i in range(3000):
            t=i/50; contact=10<=t<50; moving=30<=t<40
            pulse=np.sin(2*np.pi*1.2*t)
            red=60000+800*pulse+rng.normal(0,25) if contact else 50+rng.normal(0,5)
            ir=80000+1200*pulse+rng.normal(0,25) if contact else 50+rng.normal(0,5)
            w.writerow(('synthetic',i,i*20000,round(red),round(ir),0))
            v.writerow(('synthetic',i,i*20000,0,0,1,30 if moving else 0,0,0))
    print(f'SYNTHETIC 60 s: no contact 0–10, stationary 72 BPM 10–30, motion 30–40, stationary 40–50, no contact 50–60. Files: {a.output}, {imu}')
if __name__=='__main__': main()

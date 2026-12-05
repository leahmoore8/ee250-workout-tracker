#!/usr/bin/env python3
"""Plot real raw PPG; no inferred contact labels or BPM. AI assistance: OpenAI Codex."""
import argparse
import csv
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from plot_style import apply_style, CORAL, PURPLE
from capture_ppg import FIELDS, parse_ppg

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():
        p.error('Output exists; choose a new filename')
    with a.input.open() as f:
        reader=csv.DictReader(f)
        if reader.fieldnames != list(FIELDS):
            p.error('Not a raw PPG capture')
        rows=[]
        for row in reader:
            if row['source']!='max30102': p.error('Expected real MAX30102 data')
            rows.append(parse_ppg('PPG1,'+','.join(row[k] for k in FIELDS[1:])))
    if len(rows)<2: p.error('Need at least two samples')
    d=np.asarray(rows,dtype=np.int64)
    if np.any(np.diff(d[:,0])!=1) or np.any(np.diff(d[:,1])<0):
        p.error('Discontinuous capture; do not estimate a pulse across gaps')
    t=(d[:,0]-d[0,0])/50.0
    apply_style(plt)
    fig,axes=plt.subplots(3,1,figsize=(12,8),sharex=True)
    for col,name,color in ((2,'Red',CORAL),(3,'Infrared',PURPLE)):
        axes[0].plot(t,d[:,col],color=color,label=name,lw=1)
        # Visual aid only: subtract a 1 s moving baseline, suppress edge padding.
        window=min(51,len(d)//2*2-1)
        baseline=np.convolve(d[:,col],np.ones(window)/window,mode='same')
        h=window//2
        axes[1].plot(t[h:-h],(d[:,col]-baseline)[h:-h],color=color,label=name,lw=1)
    axes[0].set_ylabel('Raw ADC counts'); axes[0].legend()
    axes[1].set_ylabel('Baseline removed\n(counts; visual aid only)')
    axes[2].step(t,d[:,4],where='post',color=CORAL)
    axes[2].set_ylabel('Quality flags'); axes[2].set_yticks([0,1,2,3])
    axes[2].set_xlabel('Nominal time from first sample (s; configured 50 Hz)')
    for ax in axes: ax.grid(alpha=.6)
    fig.suptitle('Real MAX30102 red / infrared | HR not yet estimated')
    fig.tight_layout(); fig.savefig(a.output,dpi=160)
    print(f'Saved {a.output}; {len(d)} samples; {np.count_nonzero(d[:,4])} flagged')
    print('Flags: 1=ambient overflow, 2=ADC clipping, 3=both. Zero does NOT establish valid pulse/contact.')

if __name__ == '__main__': main()

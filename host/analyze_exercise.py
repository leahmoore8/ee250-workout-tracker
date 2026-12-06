#!/usr/bin/env python3
"""Inspect six IMU channels and gravity-related proxies; preserve curl detector.
AI assistance: OpenAI Codex. Squat analysis is feature exploration, not validation.
"""
import argparse,json
from pathlib import Path
import numpy as np
from plot_imu import load_samples,CHANNELS
from processing_config import ProcessingConfig
from detect_reps import process

def match_events(actual,detected,tolerance=.75):
    # Ordered one-to-one matching: maximize matches, then minimize timing error.
    a=sorted(actual);d=sorted(detected);table=[[ (0,0,[]) for _ in range(len(d)+1)] for _ in range(len(a)+1)]
    for i in range(1,len(a)+1):
        for j in range(1,len(d)+1):
            options=[table[i-1][j],table[i][j-1]]
            if abs(a[i-1]-d[j-1])<=tolerance:
                n,e,pairs=table[i-1][j-1];options.append((n+1,e+abs(a[i-1]-d[j-1]),pairs+[[a[i-1],d[j-1]]]))
            table[i][j]=max(options,key=lambda x:(x[0],-x[1]))
    n,e,pairs=table[-1][-1]
    return dict(matched=n,false_positives=len(d)-n,missed_reps=len(a)-n,tolerance_s=tolerance,pairs=pairs)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',type=Path,required=True);p.add_argument('--output-prefix',type=Path,required=True)
    p.add_argument('--exercise',choices=('curls','squats'),required=True);p.add_argument('--actual-reps',type=int)
    p.add_argument('--annotations',type=Path,help='JSON list of manually annotated completion times in seconds from first sample')
    p.add_argument('--trial-role',choices=('calibration','independent','unspecified'),default='unspecified')
    p.add_argument('--gyro-bias',nargs=3,type=float,default=(0,0,0));p.add_argument('--accel-scale',type=float,default=1)
    a=p.parse_args()
    if not np.isfinite(a.accel_scale) or a.accel_scale<=0:p.error('Invalid scale')
    if a.actual_reps is not None and a.actual_reps<0:p.error('Invalid count')
    png=Path(str(a.output_prefix)+'.png');report=Path(str(a.output_prefix)+'.json')
    if png.exists() or report.exists():p.error('Output exists')
    t,signals,sources,intervals=load_samples(a.input);t=np.array(t)
    if max(intervals)>.1:p.error('IMU gap >100 ms; do not count across interrupted recordings')
    raw=np.array([signals[k] for k in CHANNELS]).T
    accel=raw[:,:3]/a.accel_scale;gyro=raw[:,3:]-a.gyro_bias
    gravity=np.empty_like(accel);gravity[0]=accel[0]
    for i in range(1,len(t)):
        alpha=(t[i]-t[i-1])/(.5+t[i]-t[i-1]);gravity[i]=gravity[i-1]+alpha*(accel[i]-gravity[i-1])
    unit=gravity/np.maximum(np.linalg.norm(gravity,axis=1)[:,None],1e-9)
    reference=np.mean(unit[t<1],axis=0);reference/=max(np.linalg.norm(reference),1e-9)
    tilt=np.degrees(np.arccos(np.clip(unit@reference,-1,1)))
    vertical=np.sum((accel-gravity)*unit,axis=1)
    features={k:raw[:,i] for i,k in enumerate(CHANNELS)}
    features.update(accel_magnitude_g=np.linalg.norm(accel,axis=1),gyro_magnitude_dps=np.linalg.norm(gyro,axis=1),vertical_accel_proxy_g=vertical,gravity_angle_proxy_deg=tilt)
    events=process(t,gyro[:,0])[1] if a.exercise=='curls' else None
    result=dict(input=str(a.input),source=sorted(sources),exercise=a.exercise,trial_role=a.trial_role,samples=len(t),duration_s=float(t[-1]),actual_reps=a.actual_reps,detected_reps=len(events) if events is not None else None,events_s=events,false_positives=None,missed_reps=None,accel_scale=a.accel_scale,gyro_bias=a.gyro_bias)
    if events is not None and a.actual_reps is not None:
        result.update(signed_count_error=len(events)-a.actual_reps,absolute_count_error=abs(len(events)-a.actual_reps),count_error_percent=100*abs(len(events)-a.actual_reps)/a.actual_reps if a.actual_reps else None)
    if a.annotations and events is not None:
        actual=json.loads(a.annotations.read_text())
        if not isinstance(actual,list) or not all(type(v) in (int,float) and np.isfinite(v) and 0<=v<=t[-1] for v in actual):p.error('Invalid event annotations')
        if a.actual_reps is not None and len(actual)!=a.actual_reps:p.error('Count and annotation length disagree')
        result.update(match_events(actual,events))
    result['notes']='Curl detector unchanged: gx_dps, sign +1. FP/misses require event annotations; totals alone cannot identify them. Squat detector not implemented. Gravity/vertical features are approximate and affected by wrist placement and dynamic acceleration.'
    result['features']={k:dict(min=float(np.min(v)),max=float(np.max(v)),std=float(np.std(v))) for k,v in features.items()}
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from plot_style import apply_style,CORAL,PURPLE
    apply_style(plt);fig,axes=plt.subplots(5,2,figsize=(13,12),sharex=True)
    for ax,(name,v) in zip(axes.flat,features.items()):ax.plot(t,v,color=CORAL if 'accel' in name or name.startswith('a') else PURPLE,lw=.8);ax.set_ylabel(name);ax.grid(alpha=.5)
    for ax in axes[-1]:ax.set_xlabel('Seconds since first sample')
    fig.suptitle(f'{a.exercise}: six-axis signals and candidate features | source: {", ".join(sorted(sources))}')
    fig.tight_layout();png.parent.mkdir(parents=True,exist_ok=True);fig.savefig(png,dpi=150);plt.close(fig)
    report.write_text(json.dumps(result,indent=2,allow_nan=False));print(f'Saved {report} and {png}; detected reps: {result["detected_reps"]}')
if __name__=='__main__':main()

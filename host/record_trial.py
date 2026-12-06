#!/usr/bin/env python3
"""Read-only simultaneous raw IMU/PPG recorder with human labels. AI assistance: Codex.
No MQTT, OLED writes, filtering, or automatic repetition labels.
"""
import argparse
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import select
import sys
import time
import uuid
from bridge_io import Recorder
from capture_serial import parse_sample
from capture_ppg import parse_ppg, FIELDS
from plot_imu import CHANNELS


def utc():
    return datetime.now(timezone.utc).isoformat()


def slug(value):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,39}', value):
        raise argparse.ArgumentTypeError('Use 1–40 letters, numbers, hyphens or underscores')
    return value


def prefix_for(folder, participant, session, exercise, reps):
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
    return Path(folder)/f'{participant}_{session}_{exercise}_planned{reps}reps_{stamp}_{uuid.uuid4().hex[:6]}'


class Trial:
    def __init__(self, recorder):
        self.recorder=recorder
        self.previous_imu=None;self.previous_ppg=None
        self.last_imu_host=None;self.last_ppg_host=None
        self.count=0;self.malformed=0
        self.labels=Path(str(recorder.prefix)+'_labels.jsonl').open('x')
    def marker(self, text):
        words=text.strip().split(maxsplit=1)
        if not words:return
        command=words[0].lower();value=words[1] if len(words)>1 else None
        names={'b':'baseline_start','e':'exercise_start','r':'exercise_end_recovery_start',
               'rep':'observed_rep_completion','count':'actual_rep_count','hr':'reference_hr_bpm',
               'note':'note','q':'stop_requested','start':'recording_start','end':'recording_end'}
        if command not in names:raise ValueError('Use b, e, r, rep, count N, hr N, note TEXT, or q')
        if command in ('count','hr'):
            try:value=int(value)
            except (ValueError,TypeError):raise ValueError('Count/HR needs an integer')
            if not (0<=value<=10000 if command=='count' else 20<=value<=250):raise ValueError('Value outside expected range')
        if command=='note' and not value:raise ValueError('A note needs text')
        now=time.monotonic()
        row=dict(event=names[command],value=value,host_utc=utc(),host_monotonic=now,
                 latest_imu_t_us=self.previous_imu,
                 latest_ppg_read_us=None if self.previous_ppg is None else self.previous_ppg[1],
                 imu_age_ms=None if self.last_imu_host is None else round((now-self.last_imu_host)*1000,2),
                 timing='Manual Enter time, not exact biomechanical event time')
        self.labels.write(json.dumps(row)+'\n');self.labels.flush()
        print('MARK:',names[command],'' if value is None else value,flush=True)
    def consume(self,line):
        if line.startswith('PPG_ERROR,'):
            self.recorder.event(line);return
        try:
            ppg=parse_ppg(line)
            if ppg is not None:
                if self.previous_ppg is not None and (ppg[0]<=self.previous_ppg[0] or ppg[1]<self.previous_ppg[1]):
                    raise RuntimeError('PPG reset/order error; preserving separate timebases by stopping')
                self.recorder.optical('max30102',ppg);self.previous_ppg=ppg;self.last_ppg_host=time.monotonic();return
            imu=parse_sample(line)
            if imu is not None:
                t,values=imu
                if self.previous_imu is not None and t<=self.previous_imu:raise RuntimeError('IMU clock reset/order error')
                self.recorder.motion('mpu6050',self.count,t,values);self.count+=1
                self.previous_imu=t;self.last_imu_host=time.monotonic();return
        except ValueError:
            self.malformed+=1;self.recorder.event('MALFORMED '+line);return
        if line.strip():self.recorder.event(line)
    def close(self):self.labels.close()


def verify(prefix):
    """Reopen saved files; transport validity is not physiological signal quality."""
    summary={};issues=[]
    for kind,fields,clock,source in [('imu',('source','seq','t_us')+CHANNELS,'t_us','mpu6050'),('ppg',FIELDS,'read_us','max30102')]:
        with Path(str(prefix)+f'_{kind}.csv').open() as f:
            reader=csv.DictReader(f)
            if tuple(reader.fieldnames or ())!=fields:raise ValueError(f'{kind} schema mismatch')
            rows=list(reader)
        previous=None;gaps=0;flags=0;low=0;times=[]
        for row in rows:
            if row['source']!=source:raise ValueError('Unexpected source')
            seq=int(row['seq']);t=int(row[clock]);times.append(t)
            if kind=='imu':
                values=[float(row[k]) for k in CHANNELS]
                if not all(math.isfinite(v) for v in values):raise ValueError('Nonfinite IMU')
            else:
                parse_ppg('PPG1,'+','.join(row[k] for k in FIELDS[1:]))
                flags+=int(row['flags'])!=0;low+=min(int(row['red']),int(row['ir']))<10000
            if previous:
                if seq<=previous[0] or t<previous[1] or (kind=='imu' and t==previous[1]):raise ValueError('Nonmonotonic data')
                gaps+=int(seq!=previous[0]+1 or t-previous[1]>100000)
            previous=(seq,t)
        span=(times[-1]-times[0])/1e6 if len(times)>1 else 0
        rate=(len(rows)-1)/span if span else None
        summary[kind]=dict(samples=len(rows),span_seconds=span,mean_rate_hz=rate,gaps_over_100ms_or_sequence=gaps)
        if kind=='ppg':summary[kind].update(flagged_samples=flags,low_optical_samples=low)
        if len(rows)<2:issues.append(f'{kind}: fewer than two valid samples')
        if gaps:issues.append(f'{kind}: gaps present')
        if rate is not None and not 45<=rate<=55:issues.append(f'{kind}: rate outside 45–55 Hz')
    summary.update(transport_check='PASS' if not issues else 'CHECK_REQUIRED',issues=issues,
                   interpretation='Transport checks only. Low optical samples may be intentional no-contact; HR and repetition accuracy are not verified.')
    Path(str(prefix)+'_verification.json').write_text(json.dumps(summary,indent=2))
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port',required=True)
    p.add_argument('--participant',type=slug,required=True)
    p.add_argument('--session',type=slug,required=True)
    p.add_argument('--exercise',choices=('curls','squats','stationary'),required=True)
    p.add_argument('--reps',type=int,required=True,help='PLANNED repetitions, not observed ground truth; use count N to label actual total')
    p.add_argument('--seconds',type=float,default=300)
    p.add_argument('--output-dir',type=Path,default=Path('data/labeled'))
    p.add_argument('--imu-only',action='store_true',help='Require only IMU; save any PPG received but do not stop if optical sensor is absent')
    p.add_argument('--no-input',action='store_true',help='Disable interactive labels for an unattended hardware smoke test')
    a=p.parse_args()
    if a.reps<0 or not math.isfinite(a.seconds) or a.seconds<=0:p.error('Invalid reps/duration')
    import serial
    prefix=prefix_for(a.output_dir,a.participant,a.session,a.exercise,a.reps)
    rec=Recorder(prefix,dict(participant=a.participant,session=a.session,exercise=a.exercise,
        planned_reps=a.reps,actual_reps='See human labels; never inferred from planned count',
        required_sensors=['imu'] if a.imu_only else ['imu','ppg'],requested_seconds=a.seconds,created_utc=utc(),serial_mode='read_only_no_writes',
        calibration='none; unmodified raw sensor values',reference_hr='Manual hr markers or separate Garmin export'))
    trial=Trial(rec);status='fault';reason='Not started';device=None
    try:
        device=serial.Serial(port=None,baudrate=115200,timeout=.05,exclusive=True)
        device.dtr=device.rts=False;device.port=a.port;device.open();device.reset_input_buffer()
        # Flush device-side backlog as well as OS input; then align to newline.
        deadline=time.monotonic()+1
        while time.monotonic()<deadline:device.read(device.in_waiting or 1)
        device.readline()
        start=time.monotonic();next_report=start+5;buffer=b'';stdin_enabled=not a.no_input
        rec.meta['recording_start_utc']=utc();rec.meta['recording_start_monotonic']=start
        print(f'RECORDING (no serial writes): {prefix}',flush=True)
        print('Type then Enter: b=baseline, e=exercise start, r=exercise end/recovery, rep=one observed rep, count N=actual total, hr N=reference BPM, note TEXT, q=save/stop.',flush=True)
        trial.marker('start')
        while time.monotonic()-start<a.seconds:
            chunk=device.read(min(device.in_waiting or 1,4096));buffer+=chunk
            while b'\n' in buffer:
                raw,buffer=buffer.split(b'\n',1);trial.consume(raw.decode('ascii',errors='replace'))
            if len(buffer)>4096:raise RuntimeError('Serial line too long/no newline')
            now=time.monotonic()
            for kind,last in ([('IMU',trial.last_imu_host)] if a.imu_only else [('IMU',trial.last_imu_host),('PPG',trial.last_ppg_host)]):
                if now-(last if last is not None else start)>5:raise RuntimeError(f'No {kind} samples for 5 seconds')
            if stdin_enabled and select.select([sys.stdin],[],[],0)[0]:
                command=sys.stdin.readline()
                if not command:stdin_enabled=False
                else:
                    try:trial.marker(command)
                    except ValueError as exc:print(exc,flush=True)
                    if command.strip().lower()=='q':break
            if now>=next_report:
                print(f'{now-start:.0f}s | IMU {rec.meta["imu_samples"]} | PPG {rec.meta["ppg_samples"]} | malformed {trial.malformed}',flush=True)
                next_report=now+5
        status='complete';reason='Duration finished or user requested save'
    except KeyboardInterrupt:status='interrupted';reason='Ctrl+C; partial recording saved'
    except (OSError,RuntimeError,ValueError) as exc:reason=str(exc);print('STOPPED:',reason,flush=True)
    finally:
        if device is not None:device.close()
        trial.marker('end');trial.close()
        rec.meta.update(ended_utc=utc(),malformed_lines=trial.malformed)
        rec.close(status,reason)
    report=verify(prefix)
    if a.imu_only:
        report['collection_mode']='IMU required; PPG optional'
        report['imu_usable']=report['imu']['samples']>=2 and not any(x.startswith('imu:') for x in report['issues'])
        report['simultaneous_ppg_available']=report['ppg']['samples']>=2
        Path(str(prefix)+'_verification.json').write_text(json.dumps(report,indent=2))
    if status=='fault' or trial.malformed:
        report['transport_check']='CHECK_REQUIRED';report['issues'].append(reason if status=='fault' else 'Malformed sensor lines encountered')
        Path(str(prefix)+'_verification.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2));print('Saved recording prefix:',prefix,flush=True)
    if report['transport_check']!='PASS' and not (a.imu_only and report.get('imu_usable') and status!='fault' and not trial.malformed):raise SystemExit(1)

if __name__=='__main__':main()

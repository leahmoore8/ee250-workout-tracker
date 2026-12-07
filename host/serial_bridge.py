#!/usr/bin/env python3
"""Live USB to MQTT, with host metrics returned to OLED. AI assistance: OpenAI Codex."""
import argparse,csv,json,math,queue,time,uuid,signal
from bridge_io import DisplayLink, Recorder
from pathlib import Path
from types import SimpleNamespace
from capture_serial import parse_sample
from capture_ppg import parse_ppg
from mqtt_workout import connect, TOPIC
from plot_imu import CHANNELS
from live_ppg import LivePPG
from dashboard_recording import DashboardRecording

METRICS='workout/display/v1'

def display_command(data,session,previous,experimental_hr=False):
    if data.get('session')!=session or data.get('version')!=1: raise ValueError('Display session/version mismatch')
    seq=data.get('seq')
    if type(seq)!=int or seq<previous: raise ValueError('Stale display sequence')
    state=data.get('state')
    if state not in ('EXERCISING','RECOVERING','WAITING','OFFLINE'): raise ValueError('Invalid display state')
    values=[data.get(k) for k in ('set','reps','rest')]
    if any(type(v)!=int or v<0 for v in values) or values[0]>99 or values[1]>99 or values[2]>5999: raise ValueError('Display value out of bounds')
    hr=0
    candidate=data.get('hr',{})
    if experimental_hr and isinstance(candidate,dict) and candidate.get('status') in ('candidate_unvalidated','averaged_unvalidated','held_average'):
        bpm=candidate.get('bpm')
        if type(bpm) in (int,float) and math.isfinite(bpm) and 40<=bpm<=180:hr=round(bpm)
    if isinstance(candidate,dict) and candidate.get('status') in ('averaged_unvalidated','held_average') and experimental_hr:
        return f"DISPLAY2,{state},{values[0]},{values[1]},{values[2]},{hr},{int(data.get('source')=='synthetic')},{int(candidate.get('status')=='held_average')}\n",seq
    return f"DISPLAY1,{state},{values[0]},{values[1]},{values[2]},{hr},{int(data.get('source')=='synthetic')}\n",seq

def demo_rows(path):
    with path.open() as f: ppg=list(csv.DictReader(f))
    with path.with_name(path.stem+'_imu.csv').open() as f: imu=list(csv.DictReader(f))
    if len(ppg)!=len(imu) or any(x['source']!='synthetic' for x in ppg+imu): raise ValueError('Demo accepts paired synthetic fixtures only')
    start=time.monotonic()
    for i,(p,m) in enumerate(zip(ppg,imu)):
        delay=start+i/50-time.monotonic()
        if delay>0: time.sleep(delay)
        yield str(int(m['t_us'])//1000)+','+','.join(m[k] for k in CHANNELS)
        yield 'PPG1,'+','.join(p[k] for k in ('seq','read_us','red','ir','flags'))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True);g.add_argument('--port');g.add_argument('--demo',type=Path)
    p.add_argument('--host',default='127.0.0.1');p.add_argument('--mqtt-port',type=int,default=1883)
    p.add_argument('--gyro-bias',nargs=3,type=float,default=(0,0,0))
    p.add_argument('--stationary-baseline',action='store_true',help='Learn a frozen per-pose acceleration reference after 5 stationary seconds; PPG only')
    p.add_argument('--oled-hr',action='store_true',help='Opt in to clearly labeled experimental HR on OLED')
    p.add_argument('--display',choices=('read-only','auto'),default='read-only')
    p.add_argument('--record-prefix',type=Path)
    p.add_argument('--seconds',type=float,help='Stop cleanly after this many seconds')
    p.add_argument('--ppg-policy',choices=('strict','clean-tail'),default='strict')
    p.add_argument('--accel-scale',type=float,default=1.0,help='Provisional divisor; raw recordings remain unchanged')
    p.add_argument('--exercise',choices=('curls','squats'),default='curls',help='Recording label; squat counting not yet validated')
    a=p.parse_args()
    if a.stationary_baseline and a.accel_scale!=1.0:p.error('Use acceleration scale 1 with stationary baseline; do not combine corrections')
    if not math.isfinite(a.accel_scale) or a.accel_scale<=0:p.error('Invalid acceleration scale')
    if a.seconds is not None and (not math.isfinite(a.seconds) or a.seconds<=0):p.error('Invalid duration')
    def interrupt(signum,frame):raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM,interrupt)
    if not all(math.isfinite(x) for x in a.gyro_bias): p.error('Invalid bias')
    device=None; client=None; session=uuid.uuid4().hex; seq=0; previous=None; last=time.monotonic(); display_seq=-1
    capture=DashboardRecording()
    recorder=None;display=None;finish='interrupted';reason='Stopped';started=time.monotonic()
    base=dict(version=1,session=session,source='synthetic' if a.demo else 'mpu6050')
    try:
        if a.record_prefix:recorder=Recorder(a.record_prefix,dict(session=session,source=base['source'],exercise=a.exercise,gyro_bias=a.gyro_bias,accel_scale=a.accel_scale,ppg_policy=a.ppg_policy,stationary_baseline=a.stationary_baseline,display_mode=a.display,oled_experimental_hr=a.oled_hr,started_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())))
        client,failed,inbox=connect(SimpleNamespace(host=a.host,port=a.mqtt_port,topic=METRICS),subscribe=True)
        if a.demo: lines=demo_rows(a.demo)
        else:
            import serial
            device=serial.Serial(port=None,baudrate=115200,timeout=.05,write_timeout=.1,exclusive=True)
            device.dtr=device.rts=False;device.port=a.port;device.open();device.reset_input_buffer()
            # Drain device-side buffered console output before defining a new session.
            # An OS input flush cannot remove bytes queued inside the ESP32 TX driver.
            # Runtime faults/gaps after this startup phase remain fatal.
            sync_until=time.monotonic()+1.0
            while time.monotonic()<sync_until:
                startup=device.readline().decode('ascii',errors='replace')
                if recorder and startup:recorder.event('STARTUP_DRAIN '+startup)
            device.readline() # discard one possibly partial boundary line
            display=DisplayLink(device,a.display)
            lines=iter(lambda:device.readline().decode('ascii',errors='replace'),None)
        pending=[]; estimator=LivePPG(a.gyro_bias,accel_scale=a.accel_scale,policy=a.ppg_policy,stationary_baseline=a.stationary_baseline,average_display=True)
        def send(data):
            info=client.publish(TOPIC,json.dumps(data,allow_nan=False),qos=1,retain=False)
            if info.rc: raise RuntimeError('Publish queue unavailable')
            pending.append(info)
            while pending and pending[0].is_published(): pending.pop(0)
            if len(pending)>250: raise RuntimeError('MQTT acknowledgements stalled')
        print('BRIDGE READY | '+base['source'],flush=True)
        started=time.monotonic();last=started
        for line in lines:
            now=time.monotonic()
            if a.seconds is not None and now-started>=a.seconds:break
            if display:display.observe(line,now)
            if recorder and line.startswith(('DISPLAY_','PPG_ERROR,','IMU_ERROR,','ESP-ROM:')):recorder.event(line)
            if failed.is_set(): raise RuntimeError('MQTT connection lost')
            if time.monotonic()-last>3: raise RuntimeError('IMU stopped for 3 seconds')
            latest=None
            while True:
                try:
                    incoming=inbox.get_nowait()
                    decoded=json.loads(incoming)
                    if decoded.get('kind')=='recording_control':capture.command(decoded,session,base['source'])
                    else:latest=incoming
                except queue.Empty: break
            if latest is not None and device and display.status not in ('read_only','degraded'):
                try:
                    command,display_seq=display_command(json.loads(latest),session,display_seq,a.oled_hr)
                    if not seq-250<=display_seq<=seq:raise ValueError('Expired display update')
                    display.send(command,now)
                except (ValueError,TypeError,KeyError) as exc:display.degrade(exc)
            capture.sample(line)
            if line.startswith('PPG_ERROR,'):
                estimator.invalidate('sensor_fault');continue
            sample=parse_ppg(line)
            if sample is not None:
                if recorder:recorder.optical('synthetic' if a.demo else 'max30102',sample)
                estimator.sample(sample);continue
            sample=parse_sample(line)
            if sample is None: continue
            t,values=sample
            if previous is not None and not 0<t-previous<=100000: raise RuntimeError('IMU timestamp gap/reset')
            previous=t;last=time.monotonic();estimator.motion(t,values)
            if recorder:
                recorder.motion(base['source'],seq,t,values)
                if seq%50==0:recorder.event('HR_STATUS '+json.dumps(dict(t_us=t,**estimator.snapshot(t)),allow_nan=False))
            send(dict(base,type='sample',seq=seq,t_us=t,hr=estimator.snapshot(t),recording=capture.snapshot(),display=display.snapshot() if display else dict(status='demo',detail='No physical OLED'),exercise=a.exercise,**dict(zip(CHANNELS,values))))
            seq+=1
        send(dict(base,type='end',seq=seq))
        finish='complete';reason='Requested duration or demo finished'
        for info in pending:
            info.wait_for_publish(timeout=2)
            if not info.is_published(): raise RuntimeError('Final acknowledgement missing')
    except (KeyboardInterrupt,Exception) as exc:
        reason=str(exc) or 'User stopped';finish='interrupted' if isinstance(exc,KeyboardInterrupt) else 'fault'
        print('Bridge stopped: '+reason,flush=True)
        if client:
            try:
                info=client.publish(TOPIC,json.dumps(dict(base,type='fault',seq=seq,reason=str(exc)[:160] or 'Bridge stopped')),qos=1)
                info.wait_for_publish(timeout=1)
            except Exception: pass
        raise SystemExit(1)
    finally:
        capture.stop('complete' if finish=='complete' else 'interrupted',reason)
        if recorder:recorder.close(finish,reason)
        if device:
            device.close()
        if client:
            client.disconnect()
            client.loop_stop()
if __name__=='__main__':main()

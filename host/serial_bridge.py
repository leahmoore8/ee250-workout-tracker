#!/usr/bin/env python3
"""Live USB to MQTT, with host metrics returned to OLED. AI assistance: OpenAI Codex."""
import argparse,csv,json,math,queue,time,uuid
from pathlib import Path
from types import SimpleNamespace
from capture_serial import parse_sample
from capture_ppg import parse_ppg
from mqtt_workout import connect, TOPIC
from plot_imu import CHANNELS
from live_ppg import LivePPG

METRICS='workout/display/v1'

def display_command(data,session,previous):
    if data.get('session')!=session or data.get('version')!=1: raise ValueError('Display session/version mismatch')
    seq=data.get('seq')
    if type(seq)!=int or seq<previous: raise ValueError('Stale display sequence')
    state=data.get('state')
    if state not in ('EXERCISING','RECOVERING','WAITING','OFFLINE'): raise ValueError('Invalid display state')
    values=[data.get(k) for k in ('set','reps','rest')]
    if any(type(v)!=int or v<0 for v in values) or values[0]>99 or values[1]>99 or values[2]>5999: raise ValueError('Display value out of bounds')
    # HR deliberately unavailable on physical display until real validation.
    return f"DISPLAY1,{state},{values[0]},{values[1]},{values[2]},0,{int(data.get('source')=='synthetic')}\n",seq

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
    a=p.parse_args()
    if not all(math.isfinite(x) for x in a.gyro_bias): p.error('Invalid bias')
    device=None; client=None; session=uuid.uuid4().hex; seq=0; previous=None; last=time.monotonic(); display_seq=-1
    base=dict(version=1,session=session,source='synthetic' if a.demo else 'mpu6050')
    try:
        client,failed,inbox=connect(SimpleNamespace(host=a.host,port=a.mqtt_port,topic=METRICS),subscribe=True)
        if a.demo: lines=demo_rows(a.demo)
        else:
            import serial
            device=serial.Serial(port=None,baudrate=115200,timeout=.05,write_timeout=.1,exclusive=True)
            device.dtr=device.rts=False;device.port=a.port;device.open();device.reset_input_buffer();device.readline()
            lines=iter(lambda:device.readline().decode('ascii',errors='replace'),None)
        pending=[]; estimator=LivePPG(a.gyro_bias)
        def send(data):
            info=client.publish(TOPIC,json.dumps(data,allow_nan=False),qos=1,retain=False)
            if info.rc: raise RuntimeError('Publish queue unavailable')
            pending.append(info)
            while pending and pending[0].is_published(): pending.pop(0)
            if len(pending)>250: raise RuntimeError('MQTT acknowledgements stalled')
        print('BRIDGE READY | '+base['source'],flush=True)
        for line in lines:
            if failed.is_set(): raise RuntimeError('MQTT connection lost')
            if time.monotonic()-last>3: raise RuntimeError('IMU stopped for 3 seconds')
            latest=None
            while True:
                try: latest=inbox.get_nowait()
                except queue.Empty: break
            if latest is not None and device:
                command,display_seq=display_command(json.loads(latest),session,display_seq)
                if not seq-250<=display_seq<=seq: raise ValueError("Expired display update")
                device.write(command.encode())
            if line.startswith('PPG_ERROR,'):
                estimator.invalidate('sensor_fault');continue
            sample=parse_ppg(line)
            if sample is not None: estimator.sample(sample);continue
            sample=parse_sample(line)
            if sample is None: continue
            t,values=sample
            if previous is not None and not 0<t-previous<=100000: raise RuntimeError('IMU timestamp gap/reset')
            previous=t;last=time.monotonic();estimator.motion(t,values)
            send(dict(base,type='sample',seq=seq,t_us=t,hr=estimator.snapshot(t),**dict(zip(CHANNELS,values))))
            seq+=1
        send(dict(base,type='end',seq=seq))
        for info in pending:
            info.wait_for_publish(timeout=2)
            if not info.is_published(): raise RuntimeError('Final acknowledgement missing')
    except (KeyboardInterrupt,Exception) as exc:
        print('Bridge stopped: '+str(exc),flush=True)
        if client:
            try:
                info=client.publish(TOPIC,json.dumps(dict(base,type='fault',seq=seq,reason=str(exc)[:160] or 'Bridge stopped')),qos=1)
                info.wait_for_publish(timeout=1)
            except Exception: pass
        raise SystemExit(1)
    finally:
        if device:
            try: device.write(b'DISPLAY1,OFFLINE,0,0,0,0,0\n')
            except Exception: pass
            device.close()
        if client: client.disconnect();client.loop_stop()
if __name__=='__main__':main()

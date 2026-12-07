#!/usr/bin/env python3
"""Launch local broker, dashboard, and serial bridge. AI assistance: OpenAI Codex."""
import argparse,json,shutil,socket,subprocess,sys,tempfile,time
from pathlib import Path
from urllib.request import urlopen

def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True);g.add_argument('--port');g.add_argument('--demo',action='store_true')
    p.add_argument('--mqtt-port',type=int,default=1883);p.add_argument('--web-port',type=int,default=8000)
    p.add_argument('--axis',default='gy_dps',choices=('gx_dps','gy_dps','gz_dps'))
    p.add_argument('--sign',type=int,choices=(-1,1),default=-1)
    p.add_argument('--gyro-bias',type=float,nargs=3,default=(0,0,0))
    p.add_argument('--stationary-baseline',action='store_true',help='Learn a frozen per-pose acceleration reference after 5 stationary seconds; PPG only')
    p.add_argument('--oled-hr',action='store_true')
    p.add_argument('--display',choices=('read-only','auto'),default='read-only')
    p.add_argument('--record-prefix',type=Path)
    p.add_argument('--seconds',type=float)
    p.add_argument('--ppg-policy',choices=('strict','clean-tail'),default='strict')
    p.add_argument('--accel-scale',type=float,default=1.0)
    p.add_argument('--exercise',choices=('curls','squats'),default='curls')
    a=p.parse_args(); root=Path(__file__).resolve().parent
    broker=shutil.which('mosquitto') or '/opt/homebrew/opt/mosquitto/sbin/mosquitto'
    if not Path(broker).exists(): p.error('Mosquitto is not installed')
    for port in (a.mqtt_port,a.web_port):
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            try:s.bind(('127.0.0.1',port))
            except OSError:p.error(f'Port {port} is occupied; stop the existing service or choose another port')
    processes=[]
    with tempfile.TemporaryDirectory(prefix='workout-') as tmp:
        tmp=Path(tmp); config=tmp/'mosquitto.conf'
        config.write_text(f'listener {a.mqtt_port} 127.0.0.1\nallow_anonymous true\npersistence false\n')
        try:
            processes.append(subprocess.Popen([broker,'-c',str(config)],stdout=subprocess.DEVNULL))
            deadline=time.monotonic()+5
            while True:
                try:
                    with socket.create_connection(('127.0.0.1',a.mqtt_port),timeout=.2):break
                except OSError:
                    if time.monotonic()>deadline:raise RuntimeError('Broker did not start')
                    time.sleep(.1)
            bias=list(map(str,a.gyro_bias if not a.demo else (0,0,0)))
            dashboard=subprocess.Popen([sys.executable,str(root/'dashboard.py'),'--port',str(a.mqtt_port),'--web-port',str(a.web_port),'--axis',a.axis,'--sign',str(a.sign),'--gyro-bias',*bias]);processes.append(dashboard)
            url=f'http://127.0.0.1:{a.web_port}'
            deadline=time.monotonic()+8
            while True:
                try:
                    with urlopen(url+'/api/state',timeout=.3) as response: state=json.load(response)
                    if state['status']=='WAITING':break
                    if state['status']=='DISCONNECTED':raise RuntimeError(state['detail'])
                except OSError:pass
                if time.monotonic()>deadline:raise RuntimeError('Dashboard subscription did not become ready')
                time.sleep(.1)
            args=[sys.executable,str(root/'serial_bridge.py'),'--mqtt-port',str(a.mqtt_port),'--gyro-bias',*bias]
            args+=['--ppg-policy',a.ppg_policy,'--display',a.display,'--accel-scale',str(1 if a.demo else a.accel_scale),'--exercise',a.exercise]
            if a.stationary_baseline:args+=['--stationary-baseline']
            if a.oled_hr:args+=['--oled-hr']
            if a.record_prefix:args+=['--record-prefix',str(a.record_prefix)]
            if a.seconds is not None:args+=['--seconds',str(a.seconds)]
            if a.demo:
                fixture=tmp/'demo.csv'
                subprocess.run([sys.executable,str(root/'simulate_ppg.py'),'--output',str(fixture)],check=True)
                args+=['--demo',str(fixture)]
            else:args+=['--port',a.port]
            bridge=subprocess.Popen(args);processes.append(bridge)
            print('Open '+url+' | Ctrl+C stops all services started here.',flush=True)
            reported=False
            while True:
                if dashboard.poll() is not None or processes[0].poll() is not None:raise RuntimeError('A service stopped')
                if bridge.poll() is not None:
                    if bridge.returncode:raise RuntimeError('Bridge failed; see its error above')
                    if not reported:print('Capture/demo complete; dashboard remains open until Ctrl+C.',flush=True);reported=True
                time.sleep(.2)
        except KeyboardInterrupt:pass
        finally:
            for proc in reversed(processes):
                if proc.poll() is None:proc.terminate()
            for proc in processes:
                try:proc.wait(timeout=3)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
if __name__=='__main__':main()

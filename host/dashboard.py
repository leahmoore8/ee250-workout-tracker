"""Local MQTT workout dashboard. AI-assisted development: OpenAI Codex."""
import argparse
from processing_config import ProcessingConfig, add_arguments, from_args
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import queue
import threading
import time
import uuid
import copy
from manual_workout import ManualWorkout
from automatic_workout import AutomaticWorkout
from mqtt_workout import Receiver, connect, decode, TOPIC


class State:
    def __init__(self, config=None, manual=False, automatic=False):
        self.config = config or ProcessingConfig()
        self.automatic_mode=automatic
        self.manual_mode=manual
        self.pending_actions={}
        self.lock = threading.RLock()
        self.commands=queue.Queue(maxsize=20)
        self.recording=dict(state='idle',detail='Start the live bridge to record')
        self.status, self.detail = 'CONNECTING', 'Connecting to broker…'
        self.reset()

    def reset(self):
        self.receiver = Receiver(lambda text: None, self.config)
        self.receiver.reporter = self  # Reuse Receiver's existing per-sample callback.
        self.row = {}
        self.manual=AutomaticWorkout(self.config) if self.automatic_mode else ManualWorkout(self.config) if self.manual_mode else None
        self.history = deque(maxlen=1100)
        self.arrived = None
        self.display=dict(status='unknown',detail='No display feedback')
        self.exercise='curls'
        self.hr = dict(bpm=None,status='unavailable',validated=False)

    def update(self, row, tracker):
        self.row = row
        if not self.history or row['t']-self.history[-1][0] >= .019:
            self.history.append([row['t'], row['filtered']])

    def accept(self, data, now):
        with self.lock:
            if self.status == 'COMPLETE' and data['session'] != self.receiver.session:
                if data['seq'] != 0 or data['type'] != 'sample':
                    raise ValueError('New replay must start at sample zero')
                self.reset()
            before = self.receiver.expected
            done = self.receiver.accept(data)
            if before != self.receiver.expected:
                hr=data.get('hr',dict(bpm=None,status='unavailable',validated=False))
                bpm=hr.get('bpm') if isinstance(hr,dict) else None
                if not isinstance(hr,dict) or (bpm is not None and (type(bpm) not in (int,float) or not math.isfinite(bpm) or not 40<=bpm<=180)):
                    raise ValueError('Invalid HR payload')
                self.hr=dict(bpm=bpm,status=str(hr.get('status','unavailable'))[:80],validated=False)
                for key in ('age_s','average_window_s','accepted_estimates'):
                    value=hr.get(key)
                    if type(value) in (int,float) and math.isfinite(value) and value>=0:self.hr[key]=value
                self.hr['held']=hr.get('held') is True
                self.hr['signal_status']=str(hr.get('signal_status',''))[:80]
                self.hr['recovery_eligible']=False
                self.recording=data.get('recording',dict(state='unavailable',detail='Bridge does not support recording'))
                if self.manual is not None:
                    acknowledged=self.recording.get('command_id')
                    action=self.pending_actions.pop(acknowledged,None)
                    if action and not self.recording.get('error'):self.manual.command(action)
                    gyro=tuple(data[k] for k in ('gx_dps','gy_dps','gz_dps'))
                    if self.automatic_mode:self.manual.update(self.row['t'],*gyro)
                    else:self.manual.update(self.row['t'],self.config.select(self.config.correct(*gyro)))
                self.display=data.get('display',dict(status='unknown',detail='No display feedback'))
                self.exercise=data.get('exercise','curls')
                self.arrived = now
                self.status, self.detail = 'LIVE', 'Receiving measurements through MQTT.'
            if done:
                self.status, self.detail = 'COMPLETE', 'Replay finished. Final values are frozen. You can start another publisher.'

    def stale(self, now):
        with self.lock:
            if self.status == 'LIVE' and now-self.arrived > 5:
                self.status, self.detail = 'STALE', 'No new samples for 5 seconds. Values frozen; restart dashboard and publisher.'
                return True
            return False

    def disconnect(self, reason):
        with self.lock:
            self.status, self.detail = 'DISCONNECTED', reason

    def snapshot(self):
        with self.lock:
            r, row = self.receiver, self.row
            sets = [dict(s) for s in r.tracker.sets]
            manual=self.manual.snapshot() if self.manual else None
            if manual:row=manual;sets=manual['sets']
            collection_only=self.exercise=='squats'
            if collection_only:
                row=dict(row,set_number=0,reps=0,completed_sets=0,state='SQUAT RECORDING ONLY',rest_s=0)
                sets=[]
            return dict(workout=manual,recording=self.recording,display=self.display if self.status=='LIVE' else dict(status='unavailable',detail='Stream not live'),exercise=self.exercise,hr=self.hr if self.status=='LIVE' else dict(bpm=None,status='unavailable',validated=False), processing=self.config.label, status=self.status, detail=self.detail, source=r.source,
                        samples=r.expected, current_set=row.get('set_number', 0),
                        reps=row.get('reps', 0), completed_sets=row.get('completed_sets', 0),
                        total_reps=manual['total_reps'] if manual else 0 if collection_only else sum(s['reps'] for s in sets)+(r.tracker.active['reps'] if r.tracker.active else 0),
                        workout_state=row.get('state', 'IDLE'), rest_s=row.get('rest_s', 0),
                        elapsed_s=row.get('t', 0), history=list(self.history), sets=sets)


def worker(args, state, stop):
    client = None
    try:
        client, failed, inbox = connect(args, subscribe=True)
        with state.lock:
            state.status, state.detail = 'WAITING', 'Subscribed. Start the CSV publisher when ready.'
        print('READY: subscribed to MQTT. Start publisher now.', flush=True)
        while not stop.is_set():
            if failed.is_set():
                raise RuntimeError('Broker disconnected or queue overflowed. Restart dashboard and publisher.')
            try:
                payload = inbox.get(timeout=.2)
            except queue.Empty:
                if state.stale(time.monotonic()):
                    break
                continue
            state.accept(decode(payload), time.monotonic())
            while not state.commands.empty():
                command=state.commands.get_nowait()
                client.publish('workout/display/v1',json.dumps(command),qos=1,retain=False)
            now=time.monotonic()
            if now-getattr(state,'last_display',0)>=2:
                snap=state.snapshot(); state.last_display=now
                mode={'EXERCISING':'EXERCISING','RESTING':'RECOVERING'}.get(snap['workout_state'],'WAITING')
                if snap['status']!='LIVE': mode='OFFLINE'
                message=dict(version=1,session=state.receiver.session,seq=state.receiver.expected,source=snap['source'],state=mode,hr=snap['hr'],
                             set=min(99,snap['current_set']),reps=min(99,snap['reps']),rest=min(5999,max(0,int(snap['rest_s']))))
                info=client.publish('workout/display/v1',json.dumps(message),qos=1,retain=False)
                if info.rc: raise RuntimeError('Display publish failed')
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        state.disconnect(str(exc))
    finally:
        if client:
            client.disconnect()
            client.loop_stop()


def handler(state):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            try:
                if self.path!='/api/recording':raise ValueError('Unknown endpoint')
                if self.headers.get('Origin') not in (None,'http://'+self.headers.get('Host','')):raise ValueError('Origin mismatch')
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=4096:raise ValueError('Invalid request size')
                data=json.loads(self.rfile.read(size))
                with state.lock:
                    if state.status!='LIVE':raise ValueError('Start live hardware streaming first')
                    if not isinstance(data,dict):raise ValueError('Invalid request')
                    if state.manual is not None:
                        action=data.get('action')
                        if state.automatic_mode:
                            if action not in ('start_workout','end_workout'):raise ValueError('Use Start workout or End workout')
                            if action=='start_workout' and state.manual.running:raise ValueError('Workout already running')
                            if action=='end_workout' and not state.manual.running:raise ValueError('No workout running')
                        elif action not in ('start_set','end_set','end_workout'):raise ValueError('Use Start set, End set, or End workout')
                        if state.pending_actions:raise ValueError('Previous command is still pending')
                        if action=='start_set' and state.manual.active is not None:raise ValueError('End the current set first')
                        if action=='end_set' and state.manual.active is None:raise ValueError('No active set')
                    if state.manual is not None:
                        summary=copy.deepcopy(state.manual)
                        if action=='end_workout':summary.command(action)
                        data['detected_workout']=summary.snapshot()
                        data['processing']=state.config.label
                    data.update(kind='recording_control',session=state.receiver.session,id=uuid.uuid4().hex)
                    state.commands.put_nowait(data)
                    if state.manual is not None:state.pending_actions[data['id']]=data['action']
                body=json.dumps(dict(queued=True,id=data['id'])).encode();self.send_response(202)
            except (ValueError,queue.Full) as exc:
                body=json.dumps(dict(error=str(exc))).encode();self.send_response(400)
            self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        def do_GET(self):
            if self.path == '/api/state':
                body, content = json.dumps(state.snapshot(), allow_nan=False).encode(), 'application/json'
            elif self.path == '/':
                body, content = Path(__file__).with_name('dashboard.html').read_bytes(), 'text/html; charset=utf-8'
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type', content)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)
        def log_message(self, *args):
            pass
    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='127.0.0.1', help='MQTT broker')
    parser.add_argument('--port', type=int, default=1883, help='MQTT port')
    parser.add_argument('--topic', default=TOPIC)
    parser.add_argument('--web-port', type=int, default=8000)
    add_arguments(parser)
    args = parser.parse_args()
    try:
        config = from_args(args)
    except ValueError as exc:
        parser.error(str(exc))
    print("Processing: " + config.label, flush=True)
    state, stop = State(config,automatic=True), threading.Event()
    try:
        server = ThreadingHTTPServer(('127.0.0.1', args.web_port), handler(state))
    except OSError as exc:
        parser.exit(1, f'Cannot start dashboard: {exc}\n')
    thread = threading.Thread(target=worker, args=(args, state, stop), daemon=True)
    thread.start()
    print(f'Open http://127.0.0.1:{args.web_port}', flush=True)
    try:
        server.serve_forever(poll_interval=.2)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
        thread.join(timeout=7)


if __name__ == '__main__':
    main()

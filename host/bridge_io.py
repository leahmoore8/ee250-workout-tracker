"""Bounded display feedback and lossless raw recording. AI assistance: OpenAI Codex."""
import csv,json,time
from pathlib import Path
from capture_ppg import FIELDS
from plot_imu import CHANNELS

class DisplayLink:
    def __init__(self,device,mode='read-only'):
        self.device=device;self.mode=mode;self.status='read_only' if mode=='read-only' else 'waiting'
        self.reason='OLED writes disabled' if mode=='read-only' else 'No command sent yet'
        self.command_id=0;self.pending=None;self.sent_at=0;self.last_ack=None
    def degrade(self,reason):
        self.status='degraded';self.reason=str(reason);self.pending=None
        try:self.device.reset_output_buffer()
        except Exception:pass
        print('OLED DEGRADED: '+self.reason+'; sensor streaming continues',flush=True)
    def observe(self,line,now):
        if self.status in ('read_only','degraded'):return
        if line.startswith('DISPLAY_ERROR,'):
            self.degrade(line.strip());return
        if line.startswith('DISPLAY_ACK,'):
            try:ident=int(line.strip().split(',')[1])
            except (ValueError,IndexError):return
            if ident==self.pending:
                self.pending=None;self.last_ack=now;self.status='acknowledged';self.reason='Firmware accepted command; physical display still requires observation'
        if self.pending is not None and now-self.sent_at>3:
            self.degrade('No firmware acknowledgment within 3 seconds')
        elif self.last_ack is not None and now-self.last_ack>5:
            self.status='waiting';self.reason='No recent acknowledged display update'
    def send(self,command,now):
        if self.status in ('read_only','degraded') or self.pending is not None or now-self.sent_at<1.8:return
        self.command_id+=1
        wire=command.rstrip('\r\n')+f',{self.command_id}\n'
        try:
            n=self.device.write(wire.encode('ascii'))
            if n!=len(wire):raise RuntimeError('Partial USB write')
            self.pending=self.command_id;self.sent_at=now
            self.status='waiting_ack';self.reason='Waiting for firmware acknowledgment'
        except Exception as exc:self.degrade(type(exc).__name__+': '+str(exc))
    def snapshot(self):return dict(status=self.status,detail=self.reason,commands=self.command_id)

class Recorder:
    def __init__(self,prefix,metadata):
        self.prefix=Path(prefix);self.prefix.parent.mkdir(parents=True,exist_ok=True)
        self.paths={k:Path(str(self.prefix)+suffix) for k,suffix in dict(imu='_imu.csv',ppg='_ppg.csv',events='_events.jsonl',session='_session.json').items()}
        if any(p.exists() for p in self.paths.values()):raise ValueError('Recording prefix exists; choose a new name')
        self.meta=dict(metadata,status='recording',imu_samples=0,ppg_samples=0)
        self.paths['session'].write_text(json.dumps(self.meta,indent=2))
        self.files={k:self.paths[k].open('x',newline='') for k in ('imu','ppg','events')}
        self.imu=csv.writer(self.files['imu']);self.ppg=csv.writer(self.files['ppg'])
        self.imu.writerow(('source','seq','t_us')+CHANNELS);self.ppg.writerow(FIELDS);self.last_flush=time.monotonic()
    def event(self,text):
        self.files['events'].write(json.dumps(dict(host_monotonic=time.monotonic(),message=text.strip()))+'\n')
    def motion(self,source,seq,t,values):
        self.imu.writerow((source,seq,t,*values));self.meta['imu_samples']+=1;self.flush()
    def optical(self,source,sample):
        self.ppg.writerow((source,*sample));self.meta['ppg_samples']+=1;self.flush()
    def flush(self):
        if time.monotonic()-self.last_flush>=1:
            for f in self.files.values():f.flush()
            self.last_flush=time.monotonic()
    def close(self,status,reason):
        for f in self.files.values():f.close()
        self.meta.update(status=status,reason=reason)
        self.paths['session'].write_text(json.dumps(self.meta,indent=2,allow_nan=False))

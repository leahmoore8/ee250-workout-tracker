"""Bridge-owned raw recording, controlled by the local dashboard. No serial writes."""
from pathlib import Path
from bridge_io import Recorder
from record_trial import Trial, prefix_for, slug, verify

class DashboardRecording:
    def __init__(self,folder=None):
        self.folder=Path(folder) if folder else Path(__file__).resolve().parents[1]/'data'/'dashboard'
        self.trial=None;self.status={'state':'idle','detail':'Ready to record'};self.seen=set()
    def command(self,c,session,source):
        if c.get('session')!=session:return
        ident=c.get('id')
        if not isinstance(ident,str) or ident in self.seen:return
        self.seen.add(ident)
        try:
            action=c.get('action')
            if action=='start':
                if self.trial:raise ValueError('Already recording')
                if source!='mpu6050':raise ValueError('Recording buttons require live hardware')
                participant=slug(c.get('participant','P01'));label=slug(c.get('label','S01'))
                exercise=c.get('exercise','curls');reps=c.get('reps',10)
                if exercise not in ('curls','squats','stationary') or type(reps)!=int or not 0<=reps<=999:raise ValueError('Invalid exercise/planned count')
                prefix=prefix_for(self.folder,participant,label,exercise,reps)
                r=Recorder(prefix,dict(participant=participant,session=label,exercise=exercise,planned_reps=reps,source=source,bridge_session=session,serial_mode='dashboard_capture_no_extra_serial_writes',calibration='none; raw values'))
                self.trial=Trial(r);self.trial.marker('start');self.status=dict(state='recording',path=str(prefix),detail='Recording raw IMU and PPG')
            elif action=='stop':self.stop()
            elif action=='mark':
                if not self.trial:raise ValueError('Start recording first')
                self.trial.marker(c.get('marker',''))
            else:raise ValueError('Unknown recording action')
            self.status['command_id']=ident
        except Exception as exc:self.status.update(detail=str(exc),command_id=ident,error=True)
    def sample(self,line):
        if self.trial:
            try:self.trial.consume(line)
            except Exception as exc:self.stop('fault',str(exc))
    def stop(self,status='complete',reason='Stopped from dashboard'):
        if not self.trial:return
        t=self.trial;self.trial=None
        t.marker('end');t.close();t.recorder.close(status,reason)
        report=verify(t.recorder.prefix)
        if status!='complete':report['transport_check']='CHECK_REQUIRED';report['issues'].append(reason)
        self.status=dict(state='saved' if status=='complete' else 'interrupted',path=str(t.recorder.prefix),detail=reason,verification=report)
    def snapshot(self):
        result=dict(self.status)
        if self.trial:result.update(imu_samples=self.trial.recorder.meta['imu_samples'],ppg_samples=self.trial.recorder.meta['ppg_samples'])
        return result

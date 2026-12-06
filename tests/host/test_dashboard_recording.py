import tempfile,unittest,json
from pathlib import Path
from dashboard_recording import DashboardRecording
class DashboardRecordingTests(unittest.TestCase):
 def test_real_raw_start_labels_stop_and_duplicate(self):
  with tempfile.TemporaryDirectory() as d:
   c=DashboardRecording(d);start=dict(id='1',session='s',action='start',participant='P01',label='test',exercise='curls',reps=10)
   c.command(start,'s','mpu6050');prefix=c.status['path'];c.command(start,'s','mpu6050')
   for i in range(10):c.sample(f'{i*20},0,0,1,0,0,0');c.sample(f'PPG1,{i},{i*20000},60000,80000,0')
   c.command(dict(id='2',session='s',action='mark',marker='count 9'),'s','mpu6050')
   c.command(dict(id='3',session='s',action='stop'),'s','mpu6050')
   self.assertEqual(c.status['verification']['imu']['samples'],10)
   self.assertEqual(c.status['verification']['transport_check'],'PASS')
   self.assertEqual(json.loads(Path(prefix+'_session.json').read_text())['planned_reps'],10)
   self.assertIn('actual_rep_count',Path(prefix+'_labels.jsonl').read_text())
 def test_wrong_session_and_synthetic_cannot_start(self):
  with tempfile.TemporaryDirectory() as d:
   c=DashboardRecording(d);cmd=dict(id='1',session='other',action='start')
   c.command(cmd,'s','mpu6050');self.assertIsNone(c.trial)
   cmd['session']='s';c.command(cmd,'s','synthetic');self.assertIsNone(c.trial)
 def test_fault_closes_partial(self):
  with tempfile.TemporaryDirectory() as d:
   c=DashboardRecording(d);c.command(dict(id='1',session='s',action='start'),'s','mpu6050')
   c.sample('20,0,0,1,0,0,0');c.sample('IMU_ERROR,failed')
   self.assertIsNone(c.trial);self.assertEqual(c.status['state'],'interrupted')

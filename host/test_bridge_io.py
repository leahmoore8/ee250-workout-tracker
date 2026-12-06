import unittest,tempfile,csv,json
from pathlib import Path
import numpy as np
from bridge_io import DisplayLink,Recorder
from live_ppg import LivePPG
from ppg_windows import evaluate
class Fake:
    def __init__(self,fail=False):self.writes=[];self.fail=fail
    def write(self,b):
        self.writes.append(b)
        if self.fail:raise TimeoutError('USB full')
        return len(b)
    def reset_output_buffer(self):pass
class IOTests(unittest.TestCase):
    def test_read_only_never_writes(self):
        d=Fake();link=DisplayLink(d);link.send('DISPLAY1,WAITING,0,0,0,0,0\n',10);self.assertEqual(d.writes,[])
    def test_timeout_degrades_once(self):
        d=Fake(True);link=DisplayLink(d,'auto')
        link.send('x',10);link.send('x',20);self.assertEqual(len(d.writes),1);self.assertEqual(link.status,'degraded')
    def test_ack_deadline(self):
        d=Fake();link=DisplayLink(d,'auto');link.send('x',10);link.observe('',14)
        self.assertEqual(link.status,'degraded')
    def test_ack_matching(self):
        d=Fake();link=DisplayLink(d,'auto');link.send('x',10);link.observe('DISPLAY_ACK,0',11)
        self.assertEqual(link.pending,1);link.observe('DISPLAY_ACK,1',11);self.assertEqual(link.status,'acknowledged')
    def test_raw_preserved(self):
        with tempfile.TemporaryDirectory() as t:
            r=Recorder(Path(t)/'test',dict(accel_scale=1.154));r.motion('mpu6050',0,10,[0,0,1.154,0,0,0]);r.optical('max30102',(10,10,5000,6000,0));r.close('complete','test')
            with r.paths['imu'].open() as stream:rows=list(csv.DictReader(stream))
            self.assertEqual(float(rows[0]['az_g']),1.154)
            with self.assertRaises(ValueError):Recorder(Path(t)/'test',{})
    def test_scale_and_no_contact_clear(self):
        p=LivePPG(accel_scale=1.154)
        p.motion(0,[0,0,1.154,0,0,0]);self.assertAlmostEqual(p.imu[-1][1][2],1)
        p.result=dict(bpm=90,status='candidate_unvalidated',validated=False)
        p.sample((0,0,20,20,0));self.assertIsNone(p.result['bpm']);self.assertEqual(len(p.ppg),0)
    def test_clean_tail_excludes_motion_not_threshold(self):
        t=np.arange(600)*20000;wave=np.sin(2*np.pi*1.2*np.arange(600)/50)
        d=np.column_stack([np.arange(600),t,60000+800*wave,80000+1200*wave,np.zeros(600)])
        g=np.zeros((600,3));a=np.tile([0,0,1],(600,1));g[10,0]=30
        self.assertIsNone(evaluate(d,t,g,a,'strict')['bpm'])
        self.assertAlmostEqual(evaluate(d,t,g,a,'clean-tail')['bpm'],72,delta=2)
        g[-1,0]=30;self.assertIsNone(evaluate(d,t,g,a,'clean-tail')['bpm'])

    def test_hr_is_opt_in_and_quality_gated(self):
        from serial_bridge import display_command
        m=dict(version=1,session='a',seq=1,state='WAITING',set=0,reps=0,rest=0,source='mpu6050',hr=dict(bpm=94.8,status='candidate_unvalidated'))
        self.assertIn(',0,0\n',display_command(m,'a',0)[0])
        self.assertIn(',95,0\n',display_command(m,'a',0,True)[0])
        m['hr']['status']='motion';self.assertIn(',0,0\n',display_command(m,'a',0,True)[0])
    def test_event_matching(self):
        from analyze_exercise import match_events
        r=match_events([1,3,5],[1.1,2,3.1])
        self.assertEqual((r['matched'],r['false_positives'],r['missed_reps']),(2,1,1))

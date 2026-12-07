import json,unittest
import numpy as np
from live_ppg import LivePPG
from serial_bridge import display_command
from dashboard import State
from mqtt_workout import decode
from plot_imu import CHANNELS

class LiveTests(unittest.TestCase):
    def test_trailing_pulse_motion_and_stale(self):
        p=LivePPG()
        for i in range(650):
            t=i*20000;p.motion(t,[0,0,1,0,0,0]);wave=np.sin(2*np.pi*1.2*i/50)
            p.sample((i,t,60000+800*wave,80000+1200*wave,0))
        self.assertAlmostEqual(p.snapshot(t)['bpm'],72,delta=2)
        p.motion(t+20000,[0,0,1,30,0,0]);self.assertIsNone(p.snapshot(t+20000)['bpm'])
        self.assertEqual(p.snapshot(t+200000)['status'],'ppg_unavailable')
    def test_gap_restarts_warmup(self):
        p=LivePPG();p.sample((1,100,60000,80000,0));p.sample((3,20100,60000,80000,0))
        self.assertEqual(len(p.ppg),1);self.assertIsNone(p.result['bpm'])
    def test_command_validation(self):
        m=dict(version=1,session='a',seq=10,state='EXERCISING',set=1,reps=8,rest=0,source='mpu6050')
        self.assertEqual(display_command(m,'a',0)[0],'DISPLAY1,EXERCISING,1,8,0,0,0\n')
        for changes in ({'session':'old'},{'seq':-1},{'reps':100},{'state':'bad'}):
            with self.assertRaises(ValueError):display_command(dict(m,**changes),'a',0)
    def test_dashboard_fault_and_stale_clear_hr(self):
        s=State();d=dict(version=1,session='a',source='synthetic',seq=0,type='sample',t_us=0,hr=dict(bpm=72,status='candidate_unvalidated'))
        d.update(dict.fromkeys(CHANNELS,0));s.accept(decode(json.dumps(d)),0)
        self.assertEqual(s.snapshot()['hr']['bpm'],72)
        s.stale(6);self.assertIsNone(s.snapshot()['hr']['bpm'])
        with self.assertRaises(ValueError):s.accept(decode(json.dumps(dict(d,type='fault',seq=1,reason='sensor lost'))),7)

class PPGAvailabilityTests(unittest.TestCase):
    def test_baseline_reset_does_not_mean_missing_sensor(self):
        p=LivePPG(stationary_baseline=True)
        p.sample((0,0,60000,80000,0))
        p.motion(20000,[0,0,1,0,0,0])
        self.assertEqual(p.snapshot(20000)['status'],'calibrating_stationary')
        self.assertIsNone(p.snapshot(20000)['bpm'])
        self.assertEqual(p.snapshot(200000)['status'],'ppg_unavailable')

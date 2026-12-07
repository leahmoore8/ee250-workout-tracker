import unittest
from hr_average import HRAverage
from serial_bridge import display_command

class AverageTests(unittest.TestCase):
    def good(self,bpm):return dict(bpm=bpm,status='candidate_unvalidated')
    def test_missing_is_not_zero_and_hold_is_explicit(self):
        a=HRAverage();bad=dict(bpm=None,status='motion')
        self.assertIsNone(a.snapshot(0,bad)['bpm'])
        a.accept(0,self.good(80));a.accept(1_000_000,bad);a.accept(2_000_000,self.good(100))
        s=a.snapshot(3_000_000,bad)
        self.assertEqual(s['bpm'],90);self.assertTrue(s['held']);self.assertEqual(s['age_s'],1)
        self.assertFalse(s['recovery_eligible'])
        self.assertEqual(a.snapshot(90_000_000,bad)['bpm'],90)
        self.assertEqual(a.snapshot(90_000_000,bad)['age_s'],88)
    def test_expiry_duplicate_and_resume(self):
        a=HRAverage();a.accept(0,self.good(80));a.accept(0,self.good(160))
        a.accept(10_000_000,self.good(100))
        s=a.snapshot(10_000_000,self.good(100))
        self.assertEqual(s['bpm'],100);self.assertEqual(s['accepted_estimates'],1);self.assertFalse(s['held'])
        self.assertTrue(a.snapshot(13_000_000,self.good(100))['held'])
    def test_invalid_candidates_do_not_enter_average(self):
        a=HRAverage()
        for bpm in (float('nan'),float('inf'),0,181,True):a.accept(0,self.good(bpm))
        self.assertIsNone(a.value)
    def test_oled_wire_marks_held_and_opt_out(self):
        m=dict(version=1,session='a',seq=0,state='WAITING',set=0,reps=0,rest=0,source='mpu6050',hr=dict(bpm=81,status='held_average'))
        self.assertEqual(display_command(m,'a',0,True)[0],'DISPLAY2,WAITING,0,0,0,81,0,1\n')
        self.assertEqual(display_command(m,'a',0,False)[0],'DISPLAY1,WAITING,0,0,0,0,0\n')

    def test_pipeline_hold_no_contact_and_restart(self):
        import numpy as np
        from live_ppg import LivePPG
        p=LivePPG(average_display=True)
        for i in range(700):
            t=i*20000;p.motion(t,[0,0,1,0,0,0]);wave=np.sin(2*np.pi*1.2*i/50)
            p.sample((i,t,60000+800*wave,80000+1200*wave,0))
        fresh=p.snapshot(t)
        self.assertAlmostEqual(fresh['bpm'],72,delta=2)
        p.motion(t+20000,[0,0,1,30,0,0])
        self.assertTrue(p.snapshot(t+20000)['held'])
        p.sample((700,t+20000,0,0,0))
        held=p.snapshot(t+20000)
        self.assertEqual(held['bpm'],fresh['bpm'])
        self.assertEqual(held['signal_status'],'no_contact_candidate')
        self.assertTrue(p.snapshot(t+1_000_000)['held'])
        self.assertIsNone(LivePPG(average_display=True).snapshot(0)['bpm'])

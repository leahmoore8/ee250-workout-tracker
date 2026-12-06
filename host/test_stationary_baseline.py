import unittest
import numpy as np
from stationary_baseline import StationaryBaseline
from live_ppg import LivePPG

class BaselineTests(unittest.TestCase):
    def test_freeze_and_reject_motion(self):
        b=StationaryBaseline()
        for i in range(251):a=b.update(i*20000,[0,0,1.16],[0,0,0])
        self.assertAlmostEqual(a[2],1)
        for i in range(251,600):b.update(i*20000,[0,0,1.24],[20,0,0])
        self.assertAlmostEqual(np.linalg.norm(b.reference),1.16)
    def test_motion_does_not_calibrate(self):
        b=StationaryBaseline()
        for i in range(600):self.assertIsNone(b.update(i*20000,[0,0,1],[15,0,0]))
    def test_rotation_requires_new_reference(self):
        b=StationaryBaseline()
        for i in range(251):b.update(i*20000,[0,0,1.16],[0,0,0])
        self.assertIsNone(b.update(5020000,[0,1,0],[0,0,0]))
        self.assertIsNone(b.reference)
    def test_live_clean_segment_contact_and_motion(self):
        p=LivePPG(policy='clean-tail',stationary_baseline=True)
        for i in range(700):
            t=i*20000;p.motion(t,[0,0,1.16,0,0,0]);w=np.sin(2*np.pi*1.2*i/50)
            p.sample((i,t,60000+800*w,80000+1200*w,0))
        self.assertAlmostEqual(p.result['bpm'],72,delta=2)
        p.motion(14000000,[0,0,1.16,20,0,0]);self.assertIsNone(p.result['bpm'])
        p.sample((700,14000000,0,0,0));self.assertIsNone(p.result['bpm'])

    def test_gap_restarts_and_out_of_range_rejected(self):
        b=StationaryBaseline()
        for i in range(251):b.update(i*20000,[0,0,1],[0,0,0])
        self.assertIsNone(b.update(6000000,[0,0,1],[0,0,0]))
        self.assertIsNone(b.reference)
        self.assertIsNone(b.update(6020000,[0,0,1.5],[0,0,0]))
        self.assertEqual(b.status,'acceleration_out_of_range')

import unittest
import numpy as np
from analyze_ppg import estimate
from capture_serial import parse_sample

class ProcessingTests(unittest.TestCase):
    def setUp(self):
        self.t=np.arange(600)/50
        self.ir=80000+1200*np.sin(2*np.pi*1.2*self.t)
        self.red=60000+800*np.sin(2*np.pi*1.2*self.t)
        self.flags=np.zeros(600)
        self.g=np.zeros((600,3)); self.a=np.tile([0,0,1],(600,1))
    def run_estimate(self): return estimate(self.ir,self.red,self.flags,self.g,self.a)
    def test_known_synthetic_rate(self):
        r=self.run_estimate(); self.assertAlmostEqual(r['bpm'],72,delta=2); self.assertFalse(r['validated'])
    def test_flat_signal(self):
        self.ir[:]=80000; self.assertIsNone(self.run_estimate()['bpm'])
    def test_no_contact(self):
        self.ir[:]=20; self.assertIsNone(self.run_estimate()['bpm'])
    def test_motion(self):
        self.g[20,0]=30; self.assertEqual(self.run_estimate()['status'],'motion')
    def test_sensor_flags(self):
        self.flags[20]=1; self.assertIsNone(self.run_estimate()['bpm'])
    def test_missing_motion(self):
        self.g=None; self.assertEqual(self.run_estimate()['status'],'motion_unavailable')
    def test_nonfinite(self):
        self.ir[0]=np.nan; self.assertIsNone(self.run_estimate()['bpm'])
    def test_fault_stops_capture(self):
        for line in ('IMU_ERROR,ESP_FAIL','ESP_ERROR_CHECK failed: fault','ESP-ROM:restart'):
            with self.assertRaises(RuntimeError): parse_sample(line)

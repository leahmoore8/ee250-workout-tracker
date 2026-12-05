"""Synthetic correction checks; not real calibration. AI assistance: OpenAI Codex."""
import unittest
from processing_config import ProcessingConfig
from simulate_imu import generate_session
from track_workout import WorkoutTracker
from dashboard import State
from mqtt_workout import Receiver

class ConfigTests(unittest.TestCase):
    def test_corrected_x_inverted_matches_reference(self):
        config=ProcessingConfig('gx_dps', -1, (12,-5,3))
        reference=WorkoutTracker(); changed=WorkoutTracker(config)
        receiver=Receiver(lambda m:None,config); dashboard=State(config)
        for r in generate_session(250,2):
            t=r['t_us']/1e6
            expected=reference.update(t,r['gx_dps'],r['gy_dps'],r['gz_dps'])
            x,y,z=-r['gy_dps']+12,r['gx_dps']-5,r['gz_dps']+3
            actual=changed.update(t,x,y,z)
            self.assertEqual(expected['state'],actual['state'])
            self.assertEqual(expected['rep'],actual['rep'])
            message=dict(version=1,type='sample',session='test',source='synthetic',seq=r['seq'],t_us=r['t_us'],ax_g=0,ay_g=0,az_g=1,gx_dps=x,gy_dps=y,gz_dps=z)
            receiver.accept(message);dashboard.accept(message,t)
        self.assertEqual([s['reps'] for s in changed.sets],[10,10])
        self.assertEqual([s['reps'] for s in receiver.tracker.sets],[10,10])
        self.assertEqual(dashboard.snapshot()['total_reps'],20)
        self.assertEqual(dashboard.snapshot()['completed_sets'],2)

    def test_invalid_bias(self):
        for bias in [(0,0), (0,float('nan'),0), (0,0,float('inf'))]:
            with self.assertRaises(ValueError):ProcessingConfig(bias=bias)

    def test_defaults_do_not_modify(self):
        c=ProcessingConfig()
        self.assertEqual(c.correct(1,2,3),(1,2,3))
        self.assertEqual(c.select((1,2,3)),2)

if __name__=='__main__':unittest.main()

import unittest
from automatic_workout import AutomaticWorkout
from processing_config import ProcessingConfig
from simulate_imu import generate_session
from dashboard import State

class AutomaticTests(unittest.TestCase):
    def test_two_sets_gate_stop_and_restart(self):
        w=AutomaticWorkout(ProcessingConfig())
        rows=list(generate_session(250,2))
        def feed(rows):
            for r in rows:w.update(r['t_us']/1e6,r['gx_dps'],r['gy_dps'],r['gz_dps'])
        feed(rows);self.assertEqual(w.snapshot()['total_reps'],0)
        w.command('start_workout');feed(rows)
        s=w.snapshot();self.assertEqual((s['total_reps'],s['completed_sets']),(20,2))
        self.assertEqual(s['state'],'RESTING');self.assertGreaterEqual(s['rest_s'],9)
        w.command('end_workout');feed(rows)
        self.assertEqual(w.snapshot()['total_reps'],20)
        w.command('start_workout');self.assertEqual(w.snapshot()['total_reps'],0)
    def test_dashboard_uses_all_axes_and_acknowledged_start(self):
        s=State(automatic=True);s.pending_actions['start']='start_workout'
        for r in generate_session(250,2):
            m=dict(r,version=1,type='sample',session='auto',source='synthetic',recording={'state':'recording','command_id':'start'})
            s.accept(m,r['t_us']/1e6)
        snap=s.snapshot();self.assertTrue(snap['workout']['running'])
        self.assertEqual((snap['total_reps'],snap['completed_sets']),(20,2))
    def test_end_active_set_and_reject_double_start(self):
        w=AutomaticWorkout(ProcessingConfig());w.command('start_workout')
        with self.assertRaises(ValueError):w.command('start_workout')
        for r in generate_session(250,1):
            w.update(r['t_us']/1e6,r['gx_dps'],r['gy_dps'],r['gz_dps'])
            if w.snapshot()['total_reps']==2:break
        w.command('end_workout')
        self.assertEqual(w.snapshot()['completed_sets'],1)
        self.assertEqual(w.snapshot()['total_reps'],2)
        self.assertFalse(w.snapshot()['running'])

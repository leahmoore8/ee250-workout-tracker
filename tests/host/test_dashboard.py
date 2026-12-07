"""Dashboard state checks. AI-assisted development: OpenAI Codex."""
import unittest
from dashboard import State
from simulate_imu import generate_session
from plot_imu import CHANNELS


def messages(session='one'):
    for r in generate_session(250, 2):
        yield dict(version=1, type='sample', session=session, source='synthetic',
                   seq=r['seq'], t_us=r['t_us'], **{k:r[k] for k in CHANNELS})


class DashboardTests(unittest.TestCase):
    def test_complete_and_new_session(self):
        s=State()
        for m in messages():s.accept(m, m['t_us']/1e6)
        s.accept(dict(version=1,type='end',session='one',source='synthetic',seq=4500),90)
        result=s.snapshot()
        self.assertEqual((result['samples'], result['total_reps'],result['completed_sets']), (4500,20,2))
        self.assertEqual(result['status'],'COMPLETE')
        self.assertFalse(s.stale(100))
        s.accept(next(messages('two')),101)
        self.assertEqual(s.snapshot()['samples'],1)
        self.assertEqual(s.snapshot()['completed_sets'],0)

    def test_stale_freezes_metrics(self):
        s=State()
        for m in messages():
            s.accept(m,m['t_us']/1e6)
            if m['t_us']>=39000000:break
        before=s.snapshot()['rest_s']
        self.assertTrue(s.stale(45))
        self.assertEqual(s.snapshot()['status'],'STALE')
        self.assertEqual(s.snapshot()['rest_s'],before)

    def test_history_bounded_and_duplicate_ignored(self):
        s=State()
        for m in messages():s.accept(m,0)
        s.accept(m,1)
        self.assertEqual(s.snapshot()['samples'],4500)
        self.assertLessEqual(len(s.snapshot()['history']),1100)


if __name__=='__main__':unittest.main()

class ManualDashboardTests(unittest.TestCase):
    def test_acknowledged_controls_gate_counts(self):
        s=State(manual=True)
        for m in messages():
            m['recording']={'state':'recording'}
            if m['seq']==0:s.pending_actions['start']='start_set';m['recording']['command_id']='start'
            if m['seq']==2000:s.pending_actions['end']='end_workout';m['recording']['command_id']='end'
            s.accept(m,m['t_us']/1e6)
        snap=s.snapshot()
        self.assertEqual(snap['total_reps'],10)
        self.assertTrue(snap['workout']['ended'])
        self.assertEqual(snap['completed_sets'],1)

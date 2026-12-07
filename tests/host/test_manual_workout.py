import unittest,math
from manual_workout import ManualWorkout
from processing_config import ProcessingConfig
class ManualTests(unittest.TestCase):
 def test_count_only_in_set_and_end_workout(self):
  w=ManualWorkout(ProcessingConfig());t=0
  def cycles(n):
   nonlocal t
   for i in range(n*150):t+=.02;w.update(t,90*math.sin(2*math.pi*i/150))
   for i in range(15):t+=.02;w.update(t,0)
  cycles(2);self.assertEqual(w.snapshot()['total_reps'],0)
  w.command('start_set');cycles(2);w.update(t+.02,0);t+=.02
  self.assertEqual(w.snapshot()['total_reps'],2)
  w.command('end_set');cycles(2);self.assertEqual(w.snapshot()['total_reps'],2)
  self.assertGreater(w.snapshot()['rest_s'],5)
  w.command('start_set');cycles(1);w.update(t+.02,0);t+=.02
  w.command('end_workout');self.assertEqual(w.snapshot()['total_reps'],3)
  self.assertTrue(w.snapshot()['ended']);cycles(2);self.assertEqual(w.snapshot()['total_reps'],3)
  w.command('start_set');self.assertEqual(w.snapshot()['total_reps'],0)
 def test_duplicate_set_transition_rejected(self):
  w=ManualWorkout(ProcessingConfig());w.command('start_set')
  with self.assertRaises(ValueError):w.command('start_set')
  w.command('end_set')
  with self.assertRaises(ValueError):w.command('end_set')

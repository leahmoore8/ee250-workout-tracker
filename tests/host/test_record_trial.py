import csv,json,tempfile,unittest
from pathlib import Path
from bridge_io import Recorder
from record_trial import Trial,verify,prefix_for

class RecordingTests(unittest.TestCase):
    def test_interleaved_raw_and_labels(self):
        with tempfile.TemporaryDirectory() as folder:
            prefix=Path(folder)/'trial';r=Recorder(prefix,{});t=Trial(r)
            for i in range(10):
                t.consume(f'{i*20},0,0,1.154,0,0,0\n')
                t.consume(f'PPG1,{i},{i*20000},60000,80000,0\n')
            t.marker('e');t.marker('count 9');t.marker('hr 85');t.close();r.close('complete','test')
            report=verify(prefix);self.assertEqual(report['transport_check'],'PASS')
            with Path(str(prefix)+'_imu.csv').open() as f:self.assertEqual(next(csv.DictReader(f))['az_g'],'1.154')
            labels=[json.loads(s) for s in Path(str(prefix)+'_labels.jsonl').read_text().splitlines()]
            self.assertEqual(labels[1]['value'],9);self.assertEqual(labels[0]['latest_imu_t_us'],180000)
    def test_gaps_and_empty_not_pass(self):
        with tempfile.TemporaryDirectory() as folder:
            prefix=Path(folder)/'trial';r=Recorder(prefix,{});t=Trial(r)
            t.consume('PPG1,0,0,60000,80000,0');t.consume('PPG1,2,40000,60000,80000,0')
            t.close();r.close('complete','test');self.assertEqual(verify(prefix)['transport_check'],'CHECK_REQUIRED')
    def test_reset_stops_and_malformed_retained(self):
        with tempfile.TemporaryDirectory() as folder:
            r=Recorder(Path(folder)/'trial',{});t=Trial(r)
            t.consume('20,0,0,1,0,0,0');t.consume('PPG1,bad')
            self.assertEqual(t.malformed,1)
            with self.assertRaises(RuntimeError):t.consume('0,0,0,1,0,0,0')
            with self.assertRaises(ValueError):t.marker('count -1')
            t.close();r.close('fault','test')
    def test_unique_names(self):
        self.assertNotEqual(prefix_for('/tmp','P01','S01','curls',10),prefix_for('/tmp','P01','S01','curls',10))

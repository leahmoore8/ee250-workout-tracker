"""Raw serial compatibility tests. AI assistance: OpenAI Codex."""
import unittest
from capture_ppg import parse_ppg
from capture_serial import parse_sample
class PPGTests(unittest.TestCase):
    def test_decode_and_imu_compatibility(self):
        line='PPG1,12,1234000,262143,5000,2'
        self.assertEqual(parse_ppg(line),(12,1234000,262143,5000,2))
        self.assertIsNone(parse_sample(line))
        self.assertIsNone(parse_ppg('1234,0,0,1,0,0,0'))
        self.assertEqual(parse_sample('1234,0,0,1,0,0,0')[0],1234000)
    def test_bad_rows(self):
        for line in ['PPG1,0,0,262144,1,0','PPG1,-1,0,1,1,0','PPG1,0,0,1,1,4','PPG1,0,0,1']:
            with self.assertRaises(ValueError): parse_ppg(line)
if __name__=='__main__': unittest.main()

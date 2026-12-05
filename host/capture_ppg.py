#!/usr/bin/env python3
"""Capture real raw PPG and accompanying IMU; no heart-rate estimates.
AI-assisted development: OpenAI Codex.
"""
import argparse
import csv
import math
from pathlib import Path
import time
from capture_serial import parse_sample
from plot_imu import CHANNELS

FIELDS = ('source', 'seq', 'read_us', 'red', 'ir', 'flags')

def parse_ppg(line):
    parts = line.strip().split(',')
    if not parts or parts[0] != 'PPG1':
        return None
    if len(parts) != 6:
        raise ValueError('Malformed PPG1 row')
    seq, read_us, red, ir, flags = map(int, parts[1:])
    if seq < 0 or read_us < 0 or not 0 <= red <= 262143 or not 0 <= ir <= 262143 or not 0 <= flags <= 3:
        raise ValueError('Out-of-range PPG1 row')
    return seq, read_us, red, ir, flags

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port', required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--seconds', type=float, default=50)
    a = p.parse_args()
    if not math.isfinite(a.seconds) or a.seconds <= 0:
        p.error('--seconds must be positive and finite')
    imu_path = a.output.with_name(a.output.stem + '_imu.csv')
    if a.output.exists() or imu_path.exists():
        p.error('Output exists; choose a new filename')
    import serial
    a.output.parent.mkdir(parents=True, exist_ok=True)
    n = ni = 0
    previous = None
    previous_imu = None
    start = time.monotonic()
    last_ppg = start
    phase = -1
    failed = False
    device = serial.Serial(port=None, baudrate=115200, timeout=.2, exclusive=True)
    device.dtr = device.rts = False
    device.port = a.port
    try:
        with device, a.output.open('x', newline='') as f, imu_path.open('x', newline='') as fi:
            w, wi = csv.writer(f), csv.writer(fi)
            w.writerow(FIELDS)
            wi.writerow(('source', 'seq', 't_us') + CHANNELS)
            device.reset_input_buffer()
            device.readline()
            start = last_ppg = time.monotonic()
            while time.monotonic() - start < a.seconds:
                elapsed = time.monotonic() - start
                new_phase = 0 if elapsed < 10 else 1 if elapsed < 40 else 2
                if new_phase != phase:
                    print(('Leave sensor UNCOVERED; hold still.',
                           'Place fingertip gently over sensor; hold STILL for 30 seconds.',
                           'REMOVE finger; keep sensor still.')[new_phase], flush=True)
                    phase = new_phase
                line = device.readline().decode('ascii', errors='replace')
                if line.startswith(('PPG_ERROR,', 'IMU_ERROR,', 'ESP_ERROR_CHECK failed', 'ESP-ROM:')):
                    raise ValueError(line.strip())
                sample = parse_ppg(line)
                if sample is not None:
                    if previous is not None and (sample[0] != previous[0]+1 or sample[1] < previous[1]):
                        raise ValueError('PPG sequence gap/reset or clock reversal; restart capture')
                    w.writerow(('max30102',) + sample)
                    previous = sample
                    n += 1
                    last_ppg = time.monotonic()
                    if n % 250 == 0:
                        print(f'{n} PPG samples | red={sample[2]} IR={sample[3]} flags={sample[4]}', flush=True)
                        f.flush(); fi.flush()
                else:
                    imu = parse_sample(line)
                    if imu is not None:
                        if previous_imu is not None and imu[0] <= previous_imu:
                            raise ValueError('IMU clock reset; restart capture')
                        wi.writerow(('mpu6050', ni, imu[0]) + tuple(imu[1]))
                        previous_imu = imu[0]
                        ni += 1
                if time.monotonic() - last_ppg > 5:
                    raise ValueError('No raw PPG for 5 seconds; check firmware startup log')
    except KeyboardInterrupt:
        print('Stopped; partial recording saved.')
    except (OSError, ValueError, RuntimeError, serial.SerialException) as exc:
        print(f'Capture stopped: {exc}')
        failed = True
    print(f'Saved {n} PPG samples: {a.output}; {ni} IMU samples: {imu_path}')
    if failed or n < 2:
        raise SystemExit(1)

if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Capture real ESP32 MPU6050 CSV into the existing host format.
AI assistance: OpenAI Codex. Review and acknowledge in the project write-up.
"""
import argparse
import csv
import math
from pathlib import Path
import time
from plot_imu import CHANNELS


def parse_sample(line):
    """Ignore boot/log lines; validate seven-field numeric measurements."""
    if line.startswith(('IMU_ERROR,', 'ESP_ERROR_CHECK failed', 'ESP-ROM:')):
        raise RuntimeError('Device fault/reset: ' + line.strip())
    parts = line.strip().split(',')
    if len(parts) != 7 or not parts[0].isdigit():
        return None
    timestamp = int(parts[0]) * 1000
    values = [float(value) for value in parts[1:]]
    if not all(math.isfinite(value) for value in values):
        raise ValueError('Nonfinite sensor measurement')
    return timestamp, values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--list', action='store_true', help='List serial ports and exit')
    parser.add_argument('--port')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--seconds', type=float, default=60, help='Maximum recording duration; Ctrl+C saves early')
    args = parser.parse_args()
    try:
        import serial
        from serial.tools import list_ports
    except ImportError:
        parser.error('Install serial support: python3 -m pip install -r host/requirements-serial.txt')
    if args.list:
        for port in list_ports.comports():
            print(f'{port.device}: {port.description}')
        return
    if not args.port or not args.output:
        parser.error('--port and --output are required')
    if not math.isfinite(args.seconds) or args.seconds <= 5:
        parser.error('--seconds must be finite and greater than 5')
    if args.output.exists():
        parser.error('Output exists; choose a new filename')
    failed = False
    count, skipped, first, previous, cue = 0, 0, None, None, False
    last_valid = time.monotonic()
    try:
        # Avoid intentionally asserting DTR/RTS (which can reset an ESP32).
        device = serial.Serial(port=None, baudrate=115200, timeout=.2, exclusive=True)
        device.dtr = False
        device.rts = False
        device.port = args.port
        with device:
            device.reset_input_buffer()
            device.readline()  # Discard a possibly partial first line.
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open('x', newline='') as stream:
                writer = csv.writer(stream)
                writer.writerow(('source', 'seq', 't_us') + CHANNELS)
                print('Waiting for sensor data. Hold the sensor STATIONARY.', flush=True)
                try:
                    while True:
                        raw = device.readline()
                        if time.monotonic()-last_valid > 5:
                            raise RuntimeError('No valid samples for 5 seconds; check cable, port, and monitor ownership')
                        if not raw:
                            continue
                        try:
                            sample = parse_sample(raw.decode('ascii', errors='replace'))
                        except ValueError:
                            skipped += 1
                            continue
                        if sample is None:
                            skipped += 1
                            continue
                        timestamp, values = sample
                        if previous is not None and timestamp <= previous:
                            raise RuntimeError('Device timestamp reset/repeated; capture stopped to preserve one timebase')
                        if first is None:
                            first = timestamp
                            print('Recording started: keep STILL for 5 seconds.', flush=True)
                        writer.writerow(('mpu6050', count, timestamp) + tuple(values))
                        count += 1
                        previous = timestamp
                        last_valid = time.monotonic()
                        if count % 50 == 0:
                            stream.flush()
                        elapsed = (timestamp-first)/1e6
                        if elapsed >= 5 and not cue:
                            print('GO: perform exactly 10 curls at a comfortable pace. Then hold still 5 seconds and press Ctrl+C.', flush=True)
                            cue = True
                        if elapsed >= args.seconds:
                            break
                except KeyboardInterrupt:
                    print('\nStopped by user; saving recording.')
    except (OSError, RuntimeError, serial.SerialException) as exc:
        failed = True
        print(f'Capture stopped: {exc}')
    print(f'Saved {count} real samples; skipped {skipped} log/invalid lines: {args.output}')
    if failed or count < 2:
        raise SystemExit(1)


if __name__ == '__main__':
    main()

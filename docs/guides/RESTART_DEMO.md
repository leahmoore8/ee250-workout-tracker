# Resume the working demo after restarting the laptop

Connect the ESP32 USB cable. From Terminal:

```bash
cd ~/esp/workout_tracker
.venv/bin/python host/run_workout.py --port /dev/cu.usbmodem1101 --axis gx_dps --gyro-bias 0.017 -4.811 -2.185 --display auto --mqtt-port 1887 --web-port 8004
```

Open http://127.0.0.1:8004/. Keep Terminal running. If the USB port changes,
list it with `.venv/bin/python host/capture_serial.py --list` and replace --port.
Do not run another serial monitor or recorder at the same time.

The dashboard records raw data through Start recording and Stop & save, with
phase/count labels. OLED feedback is enabled by --display auto. Leah physically
confirmed OLED rep updates on December 6. HR is experimental; squat detection is
not integrated. The next verification is a complete manually counted curl set,
set completion/rest and a stable rehearsal. Existing local recordings are preserved
under data/ but are not all tracked or uploaded to GitHub.

Host regression suite: 61 tests passed at this checkpoint. Separate offline
algorithm worktree remains unmerged. Use --display read-only only if deliberately
running without OLED feedback.

For the experimental stationary HR demonstration (firmware with `HR EST` flashed):

```bash
.venv/bin/python host/run_workout.py --port /dev/cu.usbmodem1101 --axis gx_dps --gyro-bias 0.017 -4.811 -2.185 --display auto --oled-hr --stationary-baseline --ppg-policy clean-tail --mqtt-port 1887 --web-port 8004
```

Stop the old launcher first. Hold the device still in one pose with gentle fingertip
contact. The baseline needs five stable seconds; clean optical data is needed
subsequently. No estimate is shown during rejected motion or poor signal. These
flags enable existing experimental processing, not validated HR accuracy.

# Set - EE 250 Workout Tracker
Leah Moore and Firuz Farhodov

SOURCE SUBMISSION SNAPSHOT - December 7, 2026
This repository contains the working source, automated tests, and selected real development examples. It is not the complete course submission: supply the final report PDF and video link separately, and complete the teamwork survey.

## Hardware
ESP32-S3 DevKitC-1, MPU6050 (0x68), MAX30102 (0x57), SSD1306-compatible monochrome OLED (0x3C). Shared I2C: SDA GPIO8, SCL GPIO9, 3.3 V, common ground. USB serial connects the ESP32 and laptop. MQTT runs locally on the laptop; Wi-Fi is not implemented.

## Dependencies And Setup
ESP-IDF v6.0.2 with its CMake/Ninja/compiler tools; Python 3; Mosquitto broker; pyserial, paho-mqtt, numpy, matplotlib. Python pins are in host/requirements*.txt. Install Mosquitto separately (macOS: brew install mosquitto).
From the project directory:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r host/requirements.txt
```


## Build / Flash
Activate the installed ESP-IDF environment; for the development machine:

```bash
source ~/.espressif/v6.0.2/esp-idf/export.sh
idf.py -DIDF_TARGET=esp32s3 build
idf.py -p /dev/cu.usbmodem1101 flash
```

Adjust the IDF path and USB port for your computer. sdkconfig.defaults selects USB Serial/JTAG. Build files and local sdkconfig are intentionally omitted.

## Test

```bash
.venv/bin/python tests/run_tests.py
```

These are software regression tests, not proof of real-world repetition or HR accuracy.

## Live Run
List serial ports:

```bash
.venv/bin/python host/capture_serial.py --list
```

Start the integrated application (one line):

```bash
.venv/bin/python host/run_workout.py --port /dev/cu.usbmodem1101 --axis gy_dps --sign -1 --gyro-bias 0.017 -4.811 -2.185 --display auto --oled-hr --stationary-baseline --ppg-policy clean-tail --mqtt-port 1887 --web-port 8004
```

Open http://127.0.0.1:8004/ in a browser. Close other serial monitors; only one program may own the USB port. Ctrl+C stops the launcher and its services. Axis/sign/bias values correspond to the development mounting and are not universal calibration constants.

Start workout begins recording and automatic rep/set detection. Three seconds of low corrected rotation completes a set and starts continuous rest timing. End workout closes the session and saves raw IMU/PPG, events and metadata. The next Start workout resets counters. Motion resets continuous rest; pauses can split sets. Sensors and HR processing continue outside a workout, but reps are not counted.

## Synthetic Transport Demo

```bash
.venv/bin/python host/run_workout.py --demo --mqtt-port 1887 --web-port 8004
```

This exercises the synthetic transport/visualization path, not physical hardware. Recording controls require live hardware.

## Architecture / Files
main/: ESP-IDF acquisition, sensors/, display/.
host/: launcher, USB/MQTT bridge, automatic workout tracking, HR processing, browser dashboard, recording and analysis utilities.
tests/: regression suite.
data/: six selected evidence files and provenance notes.

## Limitations And Display Behavior
Curl processing is mounting-dependent. Squat counting is not established. HR uses quality-screened optical windows and a rolling ten-second average of accepted estimates. Rejected estimates are excluded; the previous average remains displayed during motion or missing contact. The simplified UI does not identify held readings, but held/status/age are retained in API/MQTT metadata. Before an accepted estimate, HR is --. Disconnected streams clear displayed HR. This is not continuous validated exercise HR, a medical device, SpO2 measurement, or readiness advice. Stationary acceleration normalization is not a full multi-orientation calibration. I2C faults can require inspecting wiring and restarting. OLED write failure degrades to read-only acquisition.

## AI Acknowledgment
ChatGPT/OpenAI Codex assisted source code, debugging, tests, documentation and diagrams. The team assembled hardware, collected real recordings and performed physical tests. Both authors are responsible for explaining the implementation and its limitations.


## Repository map
- main/: firmware entry point, sensors/ and display/.
- host/: stable Python entry points and shared modules. Keep the files together: capture, analysis, plotting and replay modules also provide runtime helpers.
- tests/: 16 regression modules and tests/run_tests.py.
- docs/diagrams/: graphical system overview and its generator.
- data/: selected raw evidence and plots; new dashboard recordings are created here automatically.
- EE250_Final_Project_Submission.zip: source submission archive; provide the final report and video link separately.

## Selected data and provenance
- real_curls_02.csv and real_reps_x_calibrated.png: earlier nominal ten-curl calibration recording. Plot uses the earlier x-axis mounting; this is not independent validation of the current y-axis setup.
- real_ppg_finger_02.csv and real_ppg_finger_02_imu.csv: original simultaneous fingertip PPG and IMU measurements, without derived acceleration correction.
- real_ppg_finger_02_filtered.png: illustrative raw/filtered pulse waveform, not HR accuracy validation.
- integration_usb_fixed_03_verification.json: historical 125-second acquisition check, with 6,250 IMU samples, 6,263 PPG samples and 63 OLED command acknowledgments.

## Independent labeled recording
Stop the live bridge first; only one program may own the serial port.

```bash
.venv/bin/python host/record_trial.py --port /dev/cu.usbmodem1101 --participant P01 --session S01 --exercise curls --reps 10 --seconds 90
```

Type a command and Enter: b=baseline, e=exercise starts, r=exercise ends/recovery, count 10=observed total, hr 80=reference BPM, note TEXT=annotation, q=save early. --reps is the planned count, not observed ground truth. --imu-only permits missing PPG while retaining any PPG that arrives. Exercise choices include curls, squats and stationary; collecting squats does not establish squat detection accuracy.

Each session may contain _imu.csv, _ppg.csv, _labels.jsonl, _events.jsonl, _session.json and _verification.json. Preserve these together. Transport PASS does not establish repetition or HR accuracy.

## Local development archive
Historical recordings, failed trials, old diagrams, debugging files and superseded documentation have been moved outside the repository. See the dated directories under ../workout_tracker_archive/ for their preserved paths and cleanup_manifest.json with SHA-256 hashes. The local ignored data/labeled symlink preserves the separate offline-analysis scripts' hard-coded access; it is not included in the submission ZIP. On another machine, record_trial.py creates a normal data/labeled directory as needed.

## Submission checklist
Submit source code, the report PDF (at most two pages, including graphical block diagram and AI acknowledgment), and a publicly accessible narrated video (at most four minutes). Complete the teamwork survey and required demonstration. The assignment mentions README.txt in deliverables and README.pdf in the rubric; this README.md is the single maintained source, and a required export can be produced outside the repository without maintaining a second version.

ChatGPT/OpenAI Codex also assisted the documentation consolidation and submission packaging. No new hardware accuracy validation is implied by repository cleanup.

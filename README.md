# Smart Workout Tracker

**USC EE 250 · Leah Moore and Firuz Farhodov**

A wearable ESP32-S3 streams motion and optical measurements to a laptop. Python
counts curl repetitions, tracks sets/rest, estimates experimental HR, and updates
a web dashboard and wrist OLED. Dashboard buttons save labeled raw recordings.

![System overview](docs/diagrams/system_overview.png)

## Start the working system

```bash
cd ~/esp/workout_tracker
.venv/bin/python host/run_workout.py --port /dev/cu.usbmodem1101 --axis gx_dps --gyro-bias 0.017 -4.811 -2.185 --display auto --oled-hr --stationary-baseline --ppg-policy clean-tail --mqtt-port 1887 --web-port 8004
```

Open **http://127.0.0.1:8004/**. Keep the terminal running. Only one process may own
the USB port. Use Start recording / phase buttons / Stop & save on the dashboard.
For a different USB port, run `.venv/bin/python host/capture_serial.py --list`.

- [Setup and restart](docs/guides/RESTART_DEMO.md)
- [Data collection and labels](docs/guides/DATA_COLLECTION.md)
- [Team workflow](docs/guides/COLLABORATION.md)
- [Repository map](docs/guides/REPOSITORY_MAP.md)
- [Submission checklist](submission/CHECKLIST.md)
- [Diagram PDF](docs/diagrams/system_overview.pdf) · [editable SVG](docs/diagrams/system_overview.svg)

## What is verified

- Real IMU and PPG capture at approximately 50 Hz, including labeled curl, squat,
  and stationary trials. Original data and failed attempts are preserved.
- A 125-second integration run received 6,250 IMU samples, 6,263 PPG samples and
  63 OLED command acknowledgments without a serial write timeout.
- Leah physically confirmed OLED rep updates and experimental HR display.
- Dashboard recording buttons saved real IMU/PPG and passed transport checks.
- 61 host regression tests pass. Firmware builds with ESP-IDF 6.0.2.

Independent algorithm evaluation is ongoing. Squats are recording-only in the
live integration. HR is experimental and clears to -- when signal checks fail.
Stationary baseline normalization is not a full accelerometer calibration.
No SpO2 or HR-based readiness advice is implemented. Intermittent I²C faults have
occurred; faulty sessions stop or disable the affected sensor rather than emit
stale measurements. A final uninterrupted demo rehearsal is still required.

## Hardware and architecture

ESP32-S3 DevKitC-1 · MPU6050 0x68 · MAX30102 0x57 · OLED 0x3C.
Shared I²C: SDA GPIO8, SCL GPIO9, 3.3 V and common ground.

USB carries raw measurements to Python; MQTT runs locally on the laptop.
Processed metrics return over MQTT and USB to the OLED. Wi-Fi is not implemented.
One firmware task owns the shared I²C bus. The host performs rep/HR processing.

## Build and test

For a fresh Python environment: `python3 -m venv .venv`, then
`.venv/bin/python -m pip install -r host/requirements.txt`.

```bash
.venv/bin/python tests/run_tests.py
source ~/.espressif/v6.0.2/esp-idf/export.sh
idf.py -DIDF_TARGET=esp32s3 build
idf.py -p /dev/cu.usbmodem1101 flash
```

Tracked sdkconfig.defaults selects USB Serial/JTAG. An existing sdkconfig takes
precedence. Use a fresh build directory if the Python/IDF cache differs.

## Repository layout

| Folder | Contents |
|---|---|
| main/ | Acquisition entry point, sensors/, display/ |
| host/ | Working Python runtime and stable command-line entry points |
| tests/ | Host regression tests and runner |
| docs/ | guides/ and current diagrams/ |
| submission/ | Checklist and deliverable staging; older exports in drafts/ |
| data/ | Preserved recordings, labels, reference data and checks |
| archive/ | Superseded diagrams, notes and local backup copies |

Raw-data paths and the separate offline-algorithms worktree are unchanged. New
recordings are local unless explicitly shared. See data/README.md for categories.

ChatGPT/OpenAI Codex assisted code, tests, documentation and diagrams. The team
must understand the implementation and distinguish software tests from hardware
performance and independent accuracy validation.

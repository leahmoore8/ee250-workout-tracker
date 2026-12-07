# Set: Wrist-Worn IoT Workout Tracker

**Leah Moore and Firuz Farhodov**

Set is an end-to-end Internet of Things (IoT) workout monitoring system that tracks exercise repetitions, sets, rest intervals, and estimated heart rate using wrist motion and optical photoplethysmography (PPG). A wrist-mounted ESP32-S3 sensor node connects to a laptop over USB serial. Python software processes the measurements and exchanges structured messages through a local Mosquitto MQTT broker. A browser dashboard displays workout metrics, while processed results return to a wrist-mounted OLED.

Built in a custom 3D-printed enclosure, the prototype brings together embedded sensing, communication between two physical nodes, real-time signal processing, and interactive visualization. An MPU6050 measures six-axis motion, and a MAX30102 collects optical pulse signals over a shared I²C bus. The user selects **Start workout** to begin recording and automatic repetition/set detection, then **End workout** to save the session.

## What it does

- Detects curl repetitions from filtered wrist rotation and groups them into sets.
- Completes a set after three seconds of low motion and tracks continuous rest time.
- Estimates heart rate from optical pulse measurements during sufficiently stationary intervals.
- Shows workout metrics on both a local browser dashboard and the wrist OLED.
- Saves raw motion, optical measurements, and session metadata for reproducible analysis.

The current implementation is a USB-tethered prototype. Curl detection depends on sensor placement, and HR remains experimental. During rejected measurements, the display retains the previous accepted average; a visible number does not necessarily represent a fresh measurement.

## System architecture

![Set system architecture: wearable sensors and OLED connected to an ESP32, with USB linking the laptop processing and dashboard](docs/diagrams/system_overview.png)

The two physical nodes are an **ESP32-S3 DevKitC-1** and a **laptop**. The wearable contains an MPU6050 accelerometer/gyroscope, MAX30102 optical pulse sensor, and monochrome OLED. These peripherals share a 3.3 V I²C bus using **GPIO 8 for SDA** and **GPIO 9 for SCL**.

| Component | Role | I²C address |
|---|---|---|
| MPU6050 | Three-axis acceleration and angular velocity | `0x68` |
| MAX30102 | Red and infrared optical measurements | `0x57` |
| SSD1306-compatible OLED | Wrist display for workout metrics | `0x3C` |

ESP-IDF firmware acquires motion and optical measurements at approximately **50 Hz** and sends interleaved records over USB serial. A Python bridge separates the records, processes pulse measurements, and publishes motion telemetry and HR results to a local Mosquitto MQTT broker. The dashboard's Python subscriber processes motion and exposes results to the browser over HTTP. Display metrics return through MQTT and USB to the ESP32, completing the feedback loop.

MQTT runs locally on the laptop; Wi-Fi and cloud services are not implemented. The browser connects over loopback, so the dashboard is accessible only on the host computer.

## Signal processing and engineering decisions

**Repetitions and sets.** Gyroscope bias correction and a causal low-pass filter feed an ordered movement-state detector. A repetition requires sustained positive rotation, negative rotation, and a return toward zero within a valid duration. The first detected rep starts a set. Three seconds of low corrected rotation across all three axes completes it; subsequent motion resets continuous rest. The current mounting uses the inverted y-axis signal.

**Heart rate.** The host filters PPG windows in the 0.65–3 Hz band, detects pulse peaks, and estimates BPM from median inter-peak intervals. Checks for contact, signal strength, channel agreement, interval consistency, and IMU motion reject unreliable estimates. A frozen stationary acceleration reference supports motion screening; it is not a full multi-orientation calibration.

Accepted BPM estimates are averaged over a rolling ten-second interval. Rejected estimates are excluded rather than treated as zero. The last average is retained until another estimate is accepted. The simplified display shows only HR, while API/MQTT metadata preserves whether it is held and its age. HR is `--` before the first accepted estimate or when the dashboard stream disconnects. Held readings do not drive recovery recommendations.

**Acquisition and fault handling.** One firmware task owns the shared I²C bus. OLED transfers are divided into small chunks and refreshed more slowly than sensor acquisition. USB commands use bounded writes and firmware acknowledgments; display communication failures fall back to read-only acquisition. IMU faults stop acquisition explicitly rather than emitting stale motion samples. Some I²C faults require checking the wiring and restarting the device.

## Development and evidence

Development progressed from synthetic waveforms and recorded-data replay to simultaneous physical sensor acquisition, MQTT integration, and bidirectional OLED feedback.

- A real integration run captured **6,250 IMU samples and 6,263 PPG samples over approximately 125 seconds**, with 63 OLED command acknowledgments and no reported PPG gaps.
- An earlier nominal ten-curl calibration recording produced ten detected cycles. That result used an earlier mounting configuration and is not independent accuracy validation.
- Physical OLED rep and HR updates were observed during integration testing.
- The most recent regression run passed **73 software tests**, covering processing, transport, recording, automatic workout controls, and fault behavior. The cleaned source package also passed these tests after extraction.

Selected raw recordings, plots, and the integration verification summary are included in `data/`. Software test success and transport checks do not establish real-world rep or HR accuracy.

## Getting started

### Prerequisites

- ESP32-S3 and the peripherals listed above, sharing 3.3 V and ground.
- **ESP-IDF v6.0.2**, including its compiler, CMake, and Ninja tools.
- Python 3 and the packages in `host/requirements.txt`: NumPy, Matplotlib, pyserial, and paho-mqtt.
- Mosquitto installed separately. On macOS: `brew install mosquitto`.

The commands below use macOS paths. Run them from the project root and adjust the ESP-IDF installation path and USB device for your computer.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r host/requirements.txt
```

### Build and flash

```bash
source ~/.espressif/v6.0.2/esp-idf/export.sh
idf.py -DIDF_TARGET=esp32s3 build
idf.py -p /dev/cu.usbmodem1101 flash
```

`sdkconfig.defaults` selects the ESP32-S3 USB Serial/JTAG console. An existing local `sdkconfig` takes precedence. Generated build files and the Python environment are not included in the source package.

### Run with hardware

Find the serial port:

```bash
.venv/bin/python host/capture_serial.py --list
```

Launch the broker, dashboard, and serial bridge:

```bash
.venv/bin/python host/run_workout.py \
  --port /dev/cu.usbmodem1101 \
  --axis gy_dps --sign -1 \
  --gyro-bias 0.017 -4.811 -2.185 \
  --display auto --oled-hr --stationary-baseline \
  --ppg-policy clean-tail --mqtt-port 1887 --web-port 8004
```

Open **http://127.0.0.1:8004/**. Only one program may own the USB port: close other serial monitors first. Press **Ctrl+C** in the launch terminal to stop its services.

The axis, sign, and bias above correspond to the development mounting. They are not universal calibration constants.

1. Select **Start workout** to reset session counters and begin raw recording and rep detection.
2. Perform curls. Hold still for three seconds to complete the set automatically.
3. Begin another set when ready; the first detected repetition starts it.
4. Select **End workout** to close any active set, save the session, and disable counting.

Sensors and HR processing continue outside a workout. Raw session files are saved under `data/dashboard/`.

### Run without hardware

```bash
.venv/bin/python host/run_workout.py --demo --mqtt-port 1887 --web-port 8004
```

This exercises synthetic transport and visualization. Recording controls require live hardware; synthetic results are not hardware validation.

### Run the tests

```bash
.venv/bin/python tests/run_tests.py
```

## Recording and reproducibility

For independently labeled trials, stop the live bridge and run the read-only recorder:

```bash
.venv/bin/python host/record_trial.py \
  --port /dev/cu.usbmodem1101 \
  --participant P01 --session S01 --exercise curls --reps 10 --seconds 90
```

Type a command followed by Enter: `b` for baseline, `e` for exercise start, `r` for exercise end/recovery, `count 10` for an observed total, `hr 80` for a reference BPM, `note TEXT` for an annotation, and `q` to save early. The `--reps` argument is a planned count, not ground truth. `--imu-only` allows capture to continue without PPG.

Recordings preserve separate IMU/PPG CSVs, labels, diagnostic events, session metadata, and verification results. Keep each session's files together. A transport `PASS` does not mean that the detected reps or HR are correct.

Included evidence:

| Files in `data/` | Context |
|---|---|
| `real_curls_02.csv`, `real_reps_x_calibrated.png` | Earlier curl calibration and detection plot using the x-axis mounting |
| `real_ppg_finger_02.csv`, `real_ppg_finger_02_imu.csv` | Original simultaneous fingertip optical and motion samples |
| `real_ppg_finger_02_filtered.png` | Example raw and filtered infrared pulse waveform |
| `integration_usb_fixed_03_verification.json` | Historical acquisition and OLED-acknowledgment check |

## Repository structure

| Path | Contents |
|---|---|
| `main/` | Firmware entry point, `sensors/`, and `display/` |
| `host/` | Launcher, transport, processing, dashboard, capture and analysis utilities |
| `tests/` | Regression tests and their runner |
| `docs/diagrams/` | Architecture diagram, exports, and generator |
| `data/` | Selected development evidence and newly generated recordings |
| `EE250_Final_Project_Submission.zip` | Packaged source snapshot |

Shared Python helpers remain together to preserve imports and command-line entry points. Historical recordings and debugging material are archived outside the repository. On the development machine, an ignored `data/labeled` link preserves offline-analysis access; it is not required on a fresh clone, where the recorder creates its output directory normally.

## Limitations and next steps

Curl counts remain sensitive to mounting, movement speed, incidental wrist motion, and pauses. Three seconds of stillness can split a set. Squat recordings were collected, but reliable live squat counting is not established.

Optical HR is most reliable during stationary contact. The held-average display improves continuity but does not provide continuous exercise HR measurement. A completed synchronized reference evaluation is still needed. No SpO₂ calculation or physiological readiness recommendation is implemented.

Further work would prioritize secure sensor mounting, independent repetition validation across users, multi-orientation calibration, motion-artifact handling, and reference-based HR evaluation. The system is a prototype, not a medical device.

## Authors and acknowledgments

Developed by **Leah Moore and Firuz Farhodov** for USC EE 250. The team assembled the hardware, collected real recordings, performed physical testing, and selected the system's design and demonstration behavior.

ChatGPT/OpenAI Codex assisted with source code, debugging, automated tests, documentation, and diagrams.

# Smart Workout Tracker

**USC EE 250 — Final Project | Fall 2026**

**Team:** Leah Moore and Firuz Farhodov

## Overview

A wrist-worn IoT workout assistant designed to automatically count exercise repetitions, monitor heart rate, and estimate when a user is ready to begin their next set.

The system combines motion sensing, physiological sensing, real-time signal processing, and wireless communication to provide feedback during resistance training.

## System Architecture

The project consists of two main nodes:

**1. ESP32-S3 — Sensor Node**
- MPU6050 accelerometer and gyroscope for motion tracking
- MAX30102 PPG sensor for heart-rate monitoring
- I²C communication with both sensors
- Planned Wi-Fi/MQTT communication with the host

**2. MacBook — Host Node**
- Python-based sensor data processing
- IMU visualization and repetition detection
- Exercise set and rest tracking
- MQTT data reception
- Planned heart-rate recovery and readiness feedback

**Data flow:**

`MPU6050 + MAX30102 → ESP32-S3 → Wi-Fi/MQTT → Python Host → Workout Feedback`

## Hardware

| Component | Purpose |
|---|---|
| ESP32-S3 DevKitC-1 | Sensor acquisition and wireless communication |
| MPU6050 (GY-521) | 3-axis acceleration and angular velocity |
| MAX30102 | Optical PPG measurements for heart-rate estimation |
| MacBook | Data processing and visualization |
| 3D-printed enclosure | Planned wrist-mounted sensor housing |

### Planned I²C Connections

| Sensor Pin | ESP32-S3 |
|---|---|
| VCC | 3V3 |
| GND | GND |
| SDA | GPIO 8 |
| SCL | GPIO 9 |

## Software

### ESP32 Firmware — `main/`

Written in C using ESP-IDF v6.0.2.

The initial firmware includes an I²C scanner using the ESP-IDF master driver API.

### Host Software — `host/`

Written in Python.

Current source files include:

| File | Purpose |
|---|---|
| `detect_reps.py` | Repetition detection |
| `track_workout.py` | Workout state tracking |
| `plot_imu.py` | IMU data visualization |
| `simulate_imu.py` | Synthetic IMU data generation |
| `replay_live.py` | Simulated live data replay |
| `mqtt_workout.py` | MQTT workout data handling |
| `plot_style.py` | Shared plotting utilities |
| `test_*.py` | Automated tests |

See `host/README.md` for detailed host-side documentation and usage.

## Setup

### ESP32 Firmware

Requirements:
- ESP-IDF v6.0.2
- ESP32-S3 development board
- USB data cable

From the project root:

```bash
. ~/.espressif/v6.0.2/esp-idf/export.sh
idf.py set-target esp32s3
idf.py build
idf.py flash monitor
```

The ESP-IDF environment path may differ between computers. The target only needs to be set when initially configuring the project or changing targets.

### Python Host

Python 3 is required.

Refer to `host/README.md` for individual script commands, test instructions, and dependency setup.

MQTT-specific dependencies are listed in `host/requirements-mqtt.txt`.

## Development Progress

### Verified

- [x] ESP-IDF development environment configured
- [x] ESP32-S3 firmware successfully compiled
- [x] Firmware successfully flashed to ESP32-S3
- [x] I²C scanner runs and produces serial output
- [x] MPU6050 header pins soldered
- [x] GitHub repository initialized

### Implemented in Source — Validation Pending

- [ ] Python IMU visualization
- [ ] Synthetic motion data generation
- [ ] Repetition detection
- [ ] Workout state tracking
- [ ] Live data replay
- [ ] MQTT host-side processing

### Planned

- [ ] Connect MPU6050 and verify I²C address
- [ ] Acquire real six-axis motion data
- [ ] Validate rep detection against actual exercise repetitions
- [ ] Integrate MAX30102 and estimate heart rate
- [ ] Establish end-to-end ESP32-to-host MQTT communication
- [ ] Implement recovery/readiness estimation
- [ ] Build a real-time workout dashboard
- [ ] Complete wearable enclosure and system testing

## Testing and Validation

The project will be evaluated using manually counted exercise repetitions, sensor recordings, and end-to-end communication tests.

Planned evaluation metrics include:
- Rep-count accuracy
- False-positive and missed-repetition counts
- Exercise/rest state detection
- Heart-rate signal quality
- Communication reliability and latency

## AI-Assisted Development

ChatGPT and OpenAI Codex have been used to assist with project planning, software development, debugging, and documentation.

## Next Steps

1. Connect and validate the MPU6050 hardware.
2. Record real wrist-motion data during bicep curls.
3. Test and refine the rep-detection pipeline.
4. Integrate PPG measurements and MQTT communication.
5. Complete the recovery algorithm and dashboard.

**Final submission deadline: December 7, 2026.**
## OLED bring-up — December 4 (static display verified)

Added `main/oled.c` / `oled.h` on the existing GPIO 8/9 I2C bus, address 0x3C.
Photos show board marking GME12864-11-12-13, V3.22, with the 0x3C address
jumper selected. Current initialization remains provisional SSD1306 128x64;
the shared board marking alone does not identify the controller conclusively.
Static test requests WORKOUT TRACKER, SYSTEM READY, HR: --.

Built and flashed with ESP-IDF v6.0.2 using a separate build directory because
the existing build cache used a different Python interpreter. Initial test
showed blue random pixels and failed frame transfers. The 5 ms transaction
timeout converted to zero ticks at CONFIG_FREERTOS_HZ=100. Changed it to 20 ms;
probe, initialization, and the complete 1024-byte frame now succeed in the
hardware serial log. User subsequently confirmed readable WORKOUT TRACKER / SYSTEM READY text.
The static OLED and IMU acquisition are verified together; dynamic host metrics
remain unconnected.

IMU CSV format remains unchanged. The corrected firmware captured 382 samples
with min/median/max intervals 15/20/20 ms, including the OLED frame transfer.
This verifies successful bus transfers alongside approximately 50 Hz acquisition;
it does not yet verify the physical display layout or real workout metrics.

The app task owns both peripherals, so there are no concurrent I2C callers.
`oled_service()` attempts one 16-byte chunk per IMU iteration (64 chunks/frame,
about 1.28 seconds), with bounded transfer timeouts and three consecutive-failure
cutoff. OLED failure disables display writes. A physical bus stuck low can still
affect the MPU6050; software cannot isolate a shared-wire electrical fault.
`oled_show_metrics()` renders exercise/recovery/ready layouts from caller-supplied
metrics, returns busy while a frame is in progress, and marks test data TEST.
No host metrics are wired into firmware yet. Future MQTT callbacks should queue
snapshots for the app task, not call the display API concurrently.

AI assistance: OLED module and integration developed with OpenAI Codex.
Commit checkpoint recommended only after readable text and simultaneous IMU
sampling are verified; no commit or push has been performed.

## MAX30102 raw acquisition — December 4 (hardware check pending)

Added modular `main/max30102.c` / `.h` on the existing I2C bus, with part-ID
check, reset, configuration readback, and bounded FIFO reads. All sensor and
OLED bus operations stay in the app task; no second bus or concurrent caller.
Up to four red/IR samples are drained per 20 ms iteration. Normal transfers
are short; a failed transaction may still delay one IMU iteration by its bounded
20 ms timeout. PPG failures stop its acquisition without aborting the IMU loop.

Host capture saves raw red/IR plus an accompanying compatible IMU CSV.
See `host/README.md` for schema, timestamps, quality flags, and contact-test cues.
Build passed and flash hashes verified. All 28 host tests passed. First serial
checks after flashing produced boot output only, then no samples; a full power
restart has been requested. MAX30102 identity, raw readings, and concurrent
sampling rate are NOT yet verified on this firmware. Do not claim heart-rate
or recovery monitoring works. BPM, contact/motion rejection, MQTT HR, and OLED
HR integration intentionally await the raw contact test; HR remains unavailable.

AI assistance: raw PPG driver, capture/plot tools, tests and documentation were
developed with OpenAI Codex. Keep the physical-test evidence with the project.

### PPG hardware follow-up after power restart

MAX30102 returned revision 0x03 / part ID 0x15, passed configuration readback,
and produced real red/IR FIFO samples. OLED remained readable per the user.
However, two serial observations showed repeated MPU6050 I2C
ESP_ERR_INVALID_RESPONSE failures (both register writes and sample reads).
The existing ESP_ERROR_CHECK behavior resets the board on these failures.
A subsequent 15-second observation contained 21 abort messages and multiple
sequence/timebase resets; it is NOT a continuous 50 Hz recording. Short intact
segments have 20 ms median IMU spacing, which does not establish stable combined
operation. No BPM estimate should be made from these fragmented recordings.
Physical connection/power inspection and a clean repeat are required; the cause
has not been established. Logs: /private/tmp/ppg-power-restart.log and
/private/tmp/ppg-stability.log (temporary diagnostic evidence).

## Laptop integration milestone — December 5

Implemented `host/run_workout.py` for a hardware-free demo or live serial bridge,
rolling experimental HR quality/status, dashboard HR, and MQTT-to-USB OLED
commands. Firmware includes bounded USB input and host-offline/sensor-fault
screens. Physical OLED HR remains unavailable until real validation. See
`host/README.md` for launch commands, schema additions, restart policy, and
limitations. This firmware is built but has not been flashed/tested on hardware.
The last physical shared-bus communication failures are still unresolved.

## System diagrams

- [Visual overview (PDF)](docs/workout_tracker_system_diagram.pdf)
- [Visual overview (PNG)](docs/workout_tracker_system_diagram.png)
- [Editable overview (SVG)](docs/workout_tracker_system_diagram.svg)
- [Detailed architecture (PDF)](docs/workout_tracker_system_diagram_detailed.pdf)

Both diagrams distinguish the implemented laptop workflow from pending hardware
validation. The raw capture files `real_curls_01.csv`, `real_squats_01.csv`, and
`real_squats_02.csv` contain headers only, not successful recordings; they are
retained as capture-attempt artifacts. `real_curls_02.csv` contains the real
calibration recording described in `data/validation_results.md`.

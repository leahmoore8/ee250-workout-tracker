# Laptop development: first milestone

Run from the repository root with Python 3; no third-party packages are needed:

```sh
python3 host/simulate_imu.py --output /tmp/workout_tracker_simulated_imu.csv
```

The program creates a CSV with 2,250 samples representing 45 seconds at 50 Hz:
5 seconds of rest, 10 movement cycles lasting 3 seconds each, and 10 seconds
of rest. It generates the file immediately rather than waiting 45 seconds.
An existing output file is never overwritten; choose a different path to rerun.

## Record format

| Fields | Meaning |
| --- | --- |
| `source` | Always `synthetic` in this program |
| `seq` | Sample number, starting at zero |
| `t_us` | Microseconds since the start of this recording, not wall-clock time |
| `ax_g`, `ay_g`, `az_g` | Acceleration in g, including gravity |
| `gx_dps`, `gy_dps`, `gz_dps` | Angular velocity in degrees per second |
| `label_phase` | Known synthetic phase: `rest` or `movement` |
| `label_completed_reps` | Known number of fully completed synthetic cycles |

The `label_` fields are ground truth for evaluating processing, never inputs
to a rep detector. Real firmware need not produce these labels. This is an
initial recording format; networking can be added separately.

## How the generator works

`generate_samples()` uses sample indices to produce exact 20,000-microsecond
spacing. During movement, a cosine-based angle goes from 0 to 90 degrees and
back; its derivative produces the y-axis gyroscope signal. The angle also
rotates gravity between the accelerometer x and z axes. Small seeded random
noise makes reruns reproducible without making every sample identical.

`main()` handles command-line arguments and writes the samples to CSV.

This deliberately simple model omits translational acceleration, wrist
mechanics, bias, dropouts, and motion artifacts. Ten synthetic cycles do not
demonstrate ten correctly detected real curls. No rep detector exists yet.

Next: plot all six signals against `t_us`, then build processing that uses
only measurement fields. Validate the model-independent parts of the pipeline
here, and select features and tune thresholds with actual MPU6050 recordings.

AI assistance: This script and documentation were developed with OpenAI Codex.
Team members must review the implementation and explain its design choices.


## Plot the recording

The plotting script uses matplotlib (the simulator still uses only Python's
standard library). Install it into the Python environment you use for this
project, then run:

```sh
python3 -m pip install matplotlib
python3 host/plot_imu.py /tmp/workout_tracker_simulated_imu.csv --output /tmp/workout_tracker_imu.png
open /tmp/workout_tracker_imu.png
```

Choose a new output filename if the PNG already exists. The plot has six raw
traces: acceleration on the left and angular velocity on the right. Axes share
time and use consistent vertical scales within each column. The title identifies
the CSV data source. No filtering, rep detection, or ground-truth labels are used.

`load_samples()` checks required measurement columns, numeric values, and
strictly increasing timestamps, then converts microseconds to elapsed seconds.
`plot_samples()` saves the six traces as a PNG; `main()` reports sample timing.
A 45-second recording has a first-to-last timestamp span of 44.98 seconds because
the first sample is at zero and the final sample is one interval before 45.

For the default simulation, inspect the quiet intervals at 0–5 and 35–45 seconds,
the changes in x/z acceleration as gravity rotates, and the positive/negative
lobes of y angular velocity during each movement cycle. The other axes mostly
contain noise by construction. Real wrist motion may distribute across different
axes, so this does not establish the best axis for real rep counting.


## First cycle detector (synthetic validation only)

```sh
python3 host/detect_reps.py /tmp/workout_tracker_simulated_imu.csv --plot /tmp/workout_tracker_reps.png
open /tmp/workout_tracker_reps.png
python3 -m unittest discover -s host -p 'test_detect_reps.py'
```

Omit `--plot` to run without matplotlib. The default sample produces 10 events;
labels are not used by the detector. Green lines mark estimated cycle completion.
The filter and dwell checks introduce a small delay (roughly 0.1 s on this file).

`RepDetector.update()` processes one timestamp and angular velocity at a time.
A causal exponential low-pass filter uses a 0.06-second time constant. The
state machine requires positive velocity >=20 deg/s for 0.12 s, then negative
velocity <=-20 deg/s for 0.12 s, then a return above -8 deg/s for 0.06 s. A
candidate must last 0.8–6 seconds from its first qualifying positive sample.
Gaps over 0.15 seconds discard pending cycles and reset the filter. Counts
already completed are preserved. These are provisional engineering settings.

`process()` replays a CSV through this same sample-by-sample interface;
`save_plot()` draws raw/filtered traces, thresholds, and count events.

Limitations: default y-axis and sign match the synthetic generator. Returning
near zero angular velocity does not prove a full range of motion; partial
back-and-forth gestures may count. Bias, mounting changes, and real motion
artifacts are untested. This is not yet set detection or a validated curl
counter. Tests cover synthetic cycles at several speeds, noise, brief spikes,
positive-only motion, missing samples, and a cycle that exceeds the timeout.


## Two sets and a rest timer

```sh
python3 host/simulate_imu.py --sets 2 --output /tmp/workout_tracker_two_sets.csv
python3 host/track_workout.py /tmp/workout_tracker_two_sets.csv --plot /tmp/workout_tracker_sets.png
open /tmp/workout_tracker_sets.png
python3 -m unittest discover -s host -p 'test_*.py'
```

The original single-set simulation remains the default. Two blocks produce
90 seconds (4,500 samples): movement at 5–35 and 50–80 seconds, with 15 seconds
between sets. Expected output: two completed sets of 10 reps and approximately
10 seconds of final continuous rest. Choose new filenames for reruns.

`WorkoutTracker.update()` consumes one timestamp and three gyro values at a
time and reuses `RepDetector`. A first confirmed rep creates a set; preceding
motion is `MOVING`, not yet confirmed exercise. The initial state is `IDLE`.
A gyro vector magnitude below 8 deg/s continuously for 3 seconds ends a set.
The state then becomes `RESTING`; the timer includes those first 3 seconds,
so it first appears at 3, not zero. New motion resets continuous rest; another
confirmed rep starts the next set. Completed counts remain in `tracker.sets`.

A gap greater than 0.15 seconds interrupts any active set, clears rest timing,
and discards partial reps. The gap is never credited as rest. This offline
replay detects a gap when the next sample arrives; live transport will also
need a watchdog for when no new sample arrives. Ending a recording does not
force an active set to complete. Interrupted sets are explicitly labeled.

The plot uses the exact shared project palette: purple signal, coral rep
markers, pink state, and blue rest duration. No label columns drive decisions.
All thresholds are provisional. Low rotation is only a motion proxy: it does
not establish physiological recovery or distinguish every kind of exercise.
Long pauses may split sets; translational motion and bias need further work.
Heart rate and readiness are not implemented in this milestone.

AI assistance: The set tracker, simulator extension, and tests were developed
with OpenAI Codex and require contributor review and understanding.


## Real-time CSV replay

```sh
python3 host/replay_live.py /tmp/workout_tracker_two_sets.csv
```

Default playback takes approximately 90 seconds. For a nine-second check:

```sh
python3 host/replay_live.py /tmp/workout_tracker_two_sets.csv --speed 10
```

No additional dependencies are needed. The file is validated and loaded before
playback; samples are then delivered individually to `WorkoutTracker.update()`.
`paced_samples()` uses absolute deadlines on a monotonic laptop clock, so
processing time does not accumulate as extra delay on every sample. If late,
it catches up in order without dropping samples. This is best-effort Python
scheduling, not a hard real-time guarantee. Sample timestamps always come from
the CSV, even during accelerated playback.

`EventReporter` prints changes of state, each rep, completed/interrupted sets,
and one rest message per recorded second. At 10x these rest updates arrive ten
times faster. Rest begins displaying at 3 seconds because confirmation requires
3 seconds of low motion. Recording gaps retain their duration during playback
and are handled by the existing tracker when the next sample arrives. There is
no independent live-disconnect watchdog yet.

Ctrl+C stops playback cleanly. Finishing or stopping playback never forces a
set to complete. The full two-set fixture should end with 4,500 processed
samples, two completed sets, and 20 detected reps. This milestone uses a local
CSV and terminal; MQTT, hardware input, and a live dashboard are still pending.

AI assistance: The replay script and its tests were developed with OpenAI Codex.


## Local MQTT milestone

One-time setup (use the same Python environment in both client terminals):

```sh
brew install mosquitto
python3 -m pip install -r host/requirements-mqtt.txt
```

From the repository root, use three terminals in this order:

1. Broker (leave running):

```sh
$(brew --prefix mosquitto)/sbin/mosquitto -c host/mosquitto-local.conf
```

2. Subscriber; wait for `READY`:

```sh
python3 host/mqtt_workout.py subscribe
```

3. Publisher:

```sh
python3 host/mqtt_workout.py publish --input /tmp/workout_tracker_two_sets.csv
```

For a quick check, add `--speed 10` to the publisher. Expected subscriber summary:
`Received 4500 samples | 2 completed sets | 20 detected reps`.
The subscriber exits on the end marker; restart it before each new publisher
run. Stop the foreground broker with Ctrl+C when finished. If port 1883 is
already in use, inspect the existing broker rather than starting another.

`mqtt_workout.py` has two modes. `publish` uses the existing paced CSV scheduler
and sends one JSON sample per message. `subscribe` waits for a successful
subscription acknowledgement, validates data in the main thread, and calls the
existing tracker/reporter. Paho's network thread only queues received payloads.
The same topic `workout/imu/v1` carries ordered sample and end messages.
Each sample includes version=1, type=sample, a unique session, source, seq,
t_us, ax_g/ay_g/az_g, and gx_dps/gy_dps/gz_dps. Units match the CSV. Labels are
not transmitted. The end message's seq is the expected total sample count.

QoS 1 is used, without retained measurements. The publisher waits for broker
acknowledgement; this does not prove subscriber receipt, so compare subscriber
totals. The receiver ignores duplicate sequence numbers and rejects missing or
out-of-order data, changed sessions, malformed values, and non-increasing time.
Start the subscriber first: this prototype has no message history or resume.

This milestone deliberately stops on broker loss, queue overflow, or five
seconds without a message after streaming begins. It does not silently count
an outage as rest. A malformed message also aborts with a clear error. Restart
both client commands after interruption. Automatic reconnection, resume,
last-will status, and a dashboard are future work. A recording gap longer than
five seconds also triggers this timeout. Ctrl+C stops either client.

The supplied broker config binds only to 127.0.0.1, allows local anonymous
clients, and stores no persistent sessions. It does not expose the broker to
the LAN or install a startup service. This is laptop pipeline testing, not the
final two-physical-node demo. ESP32 access will need a deliberate LAN broker
configuration later. `--host`, `--port`, and `--topic` are client options.

API reference: https://eclipse.dev/paho/clients/python/docs/
Paho is pinned in requirements-mqtt.txt; matplotlib remains optional for plots.
AI assistance: MQTT code and protocol tests were developed with OpenAI Codex.

## December 4: real MPU6050 capture

Firmware acquisition is reported hardware-verified by Leah and Firuz; real rep
accuracy is not yet validated. Preserve GPIO 8/9 and the current firmware.
`capture_serial.py` converts timestamp_ms to t_us and ax/ay/az/gx/gy/gz to the
existing unit-labeled columns, with source=mpu6050. It does not subtract bias,
resample, or invent labels. Original device timestamps are retained.

Close idf.py monitor with Ctrl+] before capture. In the project directory:

```sh
python3 -m pip install -r host/requirements-serial.txt
python3 host/capture_serial.py --list
python3 host/capture_serial.py --port /dev/cu.YOUR_DEVICE --output data/real_curls_01.csv
```

Hold stationary until GO (five seconds of recorded data), perform exactly ten
curls, hold still another five seconds, then Ctrl+C. The file saves on Ctrl+C;
60 seconds is the default maximum. Keep the sensor orientation fixed relative
to your wrist and record who performed the set and any deviations separately.
No physical serial device was visible during initial Codex inspection.

```sh
python3 host/plot_imu.py data/real_curls_01.csv --output /tmp/real_curls_01.png
python3 host/detect_reps.py data/real_curls_01.csv --axis gy_dps --plot /tmp/real_reps_01.png
```

The latter is an uncalibrated baseline, not a validated choice of axis/sign.
Inspect all axes and the first stationary interval before tuning the detector.
AI assistance: capture utility developed with OpenAI Codex.

## Live local dashboard

The dashboard subscribes to MQTT directly, so it replaces the terminal subscriber.
No new dependencies beyond requirements-mqtt.txt. Run from the repository root.

Terminal 1: keep the broker running (do not launch a second broker if already up):

```sh
$(brew --prefix mosquitto)/sbin/mosquitto -c host/mosquitto-local.conf
```

Terminal 2:

```sh
python3 host/dashboard.py
```

Open http://127.0.0.1:8000 and wait for WAITING / READY. Terminal 3:

```sh
python3 host/simulate_imu.py --sets 2 --output /tmp/dashboard_two_sets.csv
python3 host/mqtt_workout.py publish --input /tmp/dashboard_two_sets.csv
```

If that CSV already exists, reuse it without regenerating. Add --speed 10 to
the publisher for a fast check. Expected result: COMPLETE, 4,500 samples,
20 total reps, two completed sets. Active-set reps reset to zero during rest;
the completed rep counts remain in history. Metrics freeze at end of stream.
New publishers with new session IDs can start another replay after COMPLETE.

The dashboard's MQTT worker reuses Receiver and its per-sample reporter hook.
A locked snapshot is polled by the browser every 200 ms. The gyroscope plot
keeps a bounded, downsampled history; processing still sees every sample.
The rest timer uses sensor time, never browser time. A five-second stream stall
shows STALE and disconnects the subscriber. Broker loss or malformed messages
show DISCONNECTED. Restart dashboard and publisher after either fault. Losing
the HTTP server also shows DISCONNECTED in the browser and freezes values.
Heart rate remains Not connected; no readiness estimate is fabricated.

December 4 verification: synthetic MQTT/HTTP integration passed with 4,500
samples, two sets and 20 reps. Stopping the publisher during rest produced
STALE with the rest value frozen. Browser narrow-layout and stale-state checks
passed. Real-sensor accuracy remains unverified. The UI uses the exact project
palette. Server is localhost-only; no deployment or external services.
AI assistance: dashboard and tests developed with OpenAI Codex.

## Shared gyro calibration, axis, and direction settings

All processing entry points now accept:

- `--axis gx_dps|gy_dps|gz_dps` (default gy_dps)
- `--sign 1|-1` (default 1)
- `--gyro-bias GX GY GZ` in degrees/second (default 0 0 0)

`processing_config.py` subtracts the measured stationary bias on all three
axes, then selects and signs the rep-detection axis. Set/rest detection uses
the magnitude of all three corrected axes. Raw CSV and MQTT measurements are
never modified. Apply these options on the subscriber/dashboard, not publisher.
The settings persist across new replay sessions in the running dashboard.

Examples below demonstrate syntax only; these are NOT measured calibration:

```sh
python3 host/detect_reps.py data/real_curls_01.csv --axis gx_dps --sign -1 --gyro-bias 0 0 0
python3 host/track_workout.py data/real_curls_01.csv --axis gx_dps --sign -1 --gyro-bias 0 0 0
python3 host/replay_live.py data/real_curls_01.csv --axis gx_dps --sign -1 --gyro-bias 0 0 0
python3 host/mqtt_workout.py subscribe --axis gx_dps --sign -1 --gyro-bias 0 0 0
python3 host/dashboard.py --axis gx_dps --sign -1 --gyro-bias 0 0 0
```

Keep defaults for the existing synthetic demo. All settings are printed at
startup; the dashboard footer exposes the active settings. No real calibration
values are installed yet. Estimate offsets from a confirmed stationary interval
of real data, select axis/sign from its motion, and validate on a separate set.
Bias correction alone does not fix mounting changes, drift or partial-motion
false positives. Detector thresholds/timing remain unchanged in this milestone.

Verification: 26 tests passed including synthetic axis permutation, sign
reversal and known biases through tracker, receiver and dashboard; defaults
retain the existing behavior. This is software validation, not real-curl
accuracy validation. AI-assisted development: OpenAI Codex.

## Raw MAX30102 PPG milestone (December 4)

Firmware now interleaves `PPG1,seq,read_us,red,ir,flags` rows with the unchanged
seven-field IMU rows. Existing `capture_serial.py` ignores the tagged PPG rows;
its IMU CSV schema and `workout/imu/v1` MQTT schema are unchanged. No PPG/BPM
is sent over MQTT yet. OLED HR stays `--`.

`seq` starts at zero after sensor initialization. Samples are red then IR,
18-bit unsigned ADC counts, configured at 50 samples/s without averaging.
`read_us` is the ESP32 FIFO read completion time; several samples in one batch
share it. It is NOT an exact optical conversion timestamp. For waveform plots,
use `(seq - first_seq)/50`; hardware sample-clock drift remains uncalibrated.
Flags: bit 0 ambient-light cancellation overflow, bit 1 ADC full-scale clipping.
Zero flags do not certify skin contact or a usable heartbeat. FIFO overflow,
reset, or I2C failure stops PPG and emits `PPG_ERROR,...`; restart the firmware
before a new recording. Sequence gaps stop the host capture.

Close any serial monitor first; only one program can own the port. Record
uncovered for 10 seconds, fingertip held gently and still over the optics for
30 seconds, then uncovered for 10 seconds. Follow printed cues:

```bash
cd ~/esp/workout_tracker
.venv/bin/python host/capture_ppg.py --port /dev/cu.usbmodem1101 --output data/ppg_contact_01.csv
.venv/bin/python host/plot_ppg.py --input data/ppg_contact_01.csv --output data/ppg_contact_01.png
```

Capture also writes `data/ppg_contact_01_imu.csv` with the existing IMU schema.
Do not run `capture_serial.py` simultaneously. Cues describe requested actions,
not verified contact labels. The second plot subtracts a moving baseline only
as a visual aid; contact transitions can cause large artifacts. This is not
a validated pulse filter, BPM estimate, or readiness assessment. The final
plot shows quality flags. Keep raw files for reviewing contact and motion.

Register configuration follows [Analog Devices MAX30102 datasheet Rev 1](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX30102.pdf):
part ID 0xFF expected 0x15 (compatible-family identity, not unique authenticity),
mode 0x03 red+IR, config 0x23 (4096 nA, 50 Hz, 411 us), LEDs 0x20 each
(approximately 6.4 mA). No SpO2 estimation is implemented.

## Offline PPG prototype and fault handling (December 5)

No hardware is required for this explicitly synthetic demo:

```bash
.venv/bin/python host/simulate_ppg.py --output /tmp/ppg_demo.csv
.venv/bin/python host/analyze_ppg.py --input /tmp/ppg_demo.csv --imu /tmp/ppg_demo_imu.csv --output /tmp/ppg_results.json
```

Choose new filenames on subsequent runs. The fixture includes a known 72 BPM
waveform, uncovered periods, and IMU motion. It tests software behavior only.
For real capture files use the same analyzer with the matching `_imu.csv` and
`--gyro-bias 0.017 -4.811 -2.185` only if that calibration remains applicable.
The analyzer requires continuous sequences and overlapping IMU timestamps.
It processes 12-second windows every second; FIFO read timestamps approximate
alignment and are not exact optical timestamps.

The offline algorithm removes frequencies outside 0.65–3 Hz, discards one-second
edges, finds separated peaks, and checks interval consistency and red/IR
agreement. Provisional gates require ADC medians >=10000, IR AC/DC standard
 deviation ratio 0.0005–0.05, channel correlation >=0.6, gyro norm <=12 deg/s,
acceleration magnitude within 0.15 g of 1 g, and no sensor flags. These thresholds
are uncalibrated heuristics. Periodic artifacts can still pass; contact is not
proven by intensity. It is not a clinical monitor or readiness recommendation.

JSON preserves source (`synthetic` or `max30102`), `validated:false`, and
`candidate_unvalidated` for estimates. Rejected windows have `bpm:null` (display
as `--`) with a reason. No estimates are wired into MQTT, dashboard, or OLED yet.
The FFT filter is offline and must not be presented as a causal live algorithm.

IMU/setup failures now emit `IMU_ERROR,...` once per second and halt acquisition
without rebooting; restart is required after checking connections. No automatic
retry conceals missing samples. PPG errors continue to disable only PPG.
Both host capture tools stop on IMU faults/reset banners; PPG capture also stops
on PPG faults. Errors return nonzero even if partial rows were saved. Partial
files remain diagnostic evidence, not a successful complete recording. OLED
may retain its last screen when acquisition stops; it is not a health indicator.
Hardware fault injection and stable combined acquisition remain unverified.

## Live laptop pipeline and one-command launcher (December 5)

From the repository root, close earlier broker/dashboard processes first:

```bash
# Hardware-free 60-second PPG quality demo (all measurements labeled synthetic):
.venv/bin/python host/run_workout.py --demo

# Connected ESP32, after flashing the new firmware and checking hardware:
.venv/bin/python host/run_workout.py --port /dev/cu.usbmodem1101 --axis gx_dps --gyro-bias 0.017 -4.811 -2.185
```

Open http://127.0.0.1:8000. Ctrl+C stops only the processes this launcher started.
Ports already occupied cause an error; alternatively choose `--mqtt-port 1884
--web-port 8001`. The launcher waits for broker connection and dashboard
subscription before starting the bridge. The synthetic demo exercises HR/contact/
motion handling, not a complete curl workout. Existing workout replay remains
available for the rep/set demonstration. Demo bias is always zero. Real calibration
values above must be rechecked if mounting or sensor conditions change.

Flow: USB serial -> `serial_bridge.py` -> MQTT `workout/imu/v1` -> dashboard's
existing workout tracker -> MQTT `workout/display/v1` -> bridge -> USB -> OLED.
The bridge is the sole serial-port owner; do not run capture or monitor alongside
it. It currently streams, not records; use the capture tools separately when
collecting calibration files. No rep-count algorithm was added to firmware.

Additive MQTT v1 extensions: sample objects may contain `hr` with `bpm` (number
or null), `status`, and `validated:false`; old recordings/publishers omit it and
show HR unavailable. `type:fault` terminates acquisition without completing an
active set. The display topic contains version/session/seq/source/state/set/reps/
rest; it is QoS 1, not retained. The bridge checks session and sequence freshness.
Legacy sample/end messages and IMU CSV columns remain unchanged.

`LivePPG` keeps bounded trailing windows (12 seconds, estimate once per second)
and uses the offline experimental filter inside each completed window. This is
a delayed rolling-window estimate, not a sample-by-sample causal filter. Motion,
contact loss and sensor flags clear candidate HR immediately; missing PPG clears
it after 100 ms. Missing/poorly aligned IMU prevents estimation. Dashboard BPM is
always labeled experimental/unvalidated, including real input; no readiness
recommendation is produced. On stale/disconnected/complete streams HR is `--`.

OLED commands are bounded newline records:
`DISPLAY1,EXERCISING|RECOVERING|WAITING|OFFLINE,set,reps,rest_seconds,0,test`.
Firmware accepts HR=0 only (rendered `--`) until real validation. Synthetic
metrics carry TEST. USB input is nonblocking, bounded to 96 bytes each loop;
frame refresh begins at most every two seconds and uses existing 16-byte slices.
After five seconds without valid commands the OLED requests HOST OFFLINE;
allow approximately 1.3 seconds for frame transmission. Sensor faults request
SENSOR FAULT; a broken shared bus may prevent any screen update. Local CSV-only
acquisition still works but will show HOST OFFLINE because no metrics are sent.

Reconnect policy is explicit: after a bridge/sensor/broker fault, stop and restart
the launcher for a fresh session. No silent joining of workouts across gaps.
The dashboard shows final values only for completed replay, or labels frozen
values stale/disconnected. A lost dashboard heartbeat triggers OLED timeout.

Software verification uses real local Mosquitto and HTTP with synthetic PPG, and
an emulated serial port for bidirectional commands and injected faults. This does
not verify ESP32 USB receive behavior, physical OLED rendering, bus stability,
or real HR accuracy. Build and flash this firmware when hardware is available,
then verify these in order: stable IMU + PPG; raw contact recording; candidate HR;
reps/sets on OLED; unplug and sensor-fault behavior. Repeated hardware IMU errors
remain unresolved by these software changes.

The live idle/moving OLED state is WAITING, not a next-set readiness recommendation.

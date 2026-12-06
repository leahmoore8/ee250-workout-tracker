# Real labeled data collection

Use `host/record_trial.py` from the repository root with `.venv/bin/python`.
This utility reads USB only: no MQTT, no OLED return commands, no filtering,
no rep detector, and no accelerometer correction. OLED HOST OFFLINE is expected.
Only one program may own the serial port; stop dashboards/bridges/monitors first.
The offline-algorithm worktree is not modified by this utility.

## Separate five-minute trials

```bash
cd ~/esp/workout_tracker
.venv/bin/python host/record_trial.py --port /dev/cu.usbmodem1101 --participant P01 --session S01 --exercise curls --reps 10 --seconds 300
.venv/bin/python host/record_trial.py --port /dev/cu.usbmodem1101 --participant P01 --session S01 --exercise squats --reps 10 --seconds 300
.venv/bin/python host/record_trial.py --port /dev/cu.usbmodem1101 --participant P01 --session S01 --exercise stationary --reps 0 --seconds 300
```
Run one command at a time. Change participant/session labels for new participants
or sessions. Repeats never overwrite: UTC microseconds plus a random suffix make
unique prefixes. `--reps` is planned, not actual ground truth.

## Human labels (type command, then Enter)

| Command | Meaning |
|---|---|
| `b` | Baseline starts |
| `e` | Exercise starts |
| `rep` | One observed repetition completes (optional helper) |
| `r` | Exercise ends and recovery starts |
| `count 10` | Actual observed total, independent of planned total |
| `hr 85` | Manually observed reference HR, in BPM |
| `note fingertip contact starts` | Free-text condition or mounting note |
| `q` | Save and stop early |

For curls/squats: record about 60 seconds of still baseline, mark `e`, perform
10 counted reps at a comfortable pace, mark `r` and `count N`, then remain still
for the rest of the 300-second continuous recording. Have a helper type labels
and count reps if possible. Markers are Enter times, not exact movement boundaries;
write delayed labels as notes, never imply retrospective labels were simultaneous.
Maintain consistent mounting/wrist posture and document it. PPG may be unusable
during motion; raw optical data is still worth preserving. During stationary
baseline/recovery, support the arm and use gentle stable contact.

For stationary trials: mark `b`, note contact position, record stable contact for
at least two minutes. If testing no contact or motion, explicitly mark each change
with `note` and return to steady contact afterward. Do not silently combine different
conditions into one unlabeled stationary segment.

Start a Garmin activity before the trial and save it afterward. Mark
`note Garmin activity recording` and optional `hr N` readings. Keep the original
Garmin FIT/TCX export for timestamp alignment. The recorder stores UTC and monotonic
host times plus latest device timestamps and sample age at every human marker.
Serial buffering and manual reaction time limit synchronization; no sub-sample
alignment is claimed. Device time is uptime, not UTC. PPG read_us is FIFO read time,
not guaranteed optical conversion time.

## Files and immediate checks

Under `data/labeled/`, each prefix has:

- `_imu.csv`: unchanged `source,seq,t_us,ax_g,ay_g,az_g,gx_dps,gy_dps,gz_dps`.
- `_ppg.csv`: unchanged `source,seq,read_us,red,ir,flags`.
- `_labels.jsonl`: observed events, values, UTC, device timestamps and age.
- `_events.jsonl`: startup/runtime diagnostics and malformed records.
- `_session.json`: participant/session, planned reps, duration, completion/fault status.
- `_verification.json`: reopened-file checks, sample counts, duration, mean rates,
  sequence/time gaps, optical flags and low optical counts.

Every five seconds the terminal reports counts for both sensors. At completion,
expect roughly 15,000 samples per sensor for 300 seconds at 50 Hz. A PASS means
transport/schema checks passed, not that pulse quality or count accuracy passed.
Missing sensor data for five seconds or a clock reset stops capture and preserves
partial files. Gaps are retained and flagged for offline segmentation. Ctrl+C also
saves partial recordings. Never treat a partial trial as a completed planned trial.
Raw data and labels are suitable for independent offline evaluation; no algorithm
predictions are written as human ground truth.

## Dashboard recording buttons

While `host/run_workout.py` is streaming live hardware, use **Record a trial**:
choose participant/session/exercise/planned reps, Start recording, mark phases,
enter actual count, then Stop & save. The bridge owns the serial port throughout;
no second capture program is launched. Recording controls work with OLED writes
turned off (`--display read-only`). Files use the same raw schemas and are saved
under `data/dashboard/` with labels and verification. Exercise selection is a
recording label, not a live detector change. Synthetic replay cannot start a real
recording. Closing the page does not stop capture; Stop & save explicitly, or stop
the bridge to preserve a partial interrupted recording. No sensor accuracy claim
is implied by a transport PASS. The local API queues commands; the page waits for
bridge acknowledgment before showing recording. Source data stays on this laptop.

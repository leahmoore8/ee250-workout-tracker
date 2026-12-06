# Host software

Start the live system with `run_workout.py`. See [restart instructions](../docs/guides/RESTART_DEMO.md)
and [data collection](../docs/guides/DATA_COLLECTION.md).

| Area | Files |
|---|---|
| Launch and transport | run_workout.py, serial_bridge.py, mqtt_workout.py, bridge_io.py |
| Dashboard and recording buttons | dashboard.py, dashboard.html, dashboard_recording.py |
| Curl processing | detect_reps.py, track_workout.py, processing_config.py |
| Experimental HR | live_ppg.py, ppg_windows.py, stationary_baseline.py, analyze_ppg.py |
| Raw capture and labeling | record_trial.py, capture_serial.py, capture_ppg.py |
| Plots and inspection | analyze_exercise.py, plot_imu.py, plot_ppg.py, plot_style.py |
| Synthetic checks and replay | simulate_imu.py, simulate_ppg.py, replay_live.py |

Modules remain together to preserve existing commands and imports. Tests live in
`../tests/host/`; run `.venv/bin/python tests/run_tests.py` from the repository root.
Install dependencies with `python -m pip install -r host/requirements.txt`.
Older implementation notes are in [the archive](../archive/host_guide_historical.md).

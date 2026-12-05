# Experimental Validation — Workout Tracker

## Experiment 1: IMU Data Acquisition

**Date:** December 4, 2026

**Objective:** Validate real-world motion acquisition and identify the optimal gyroscope configuration for bicep curl detection.

### Experimental setup

- Microcontroller: ESP32-S3
- Motion sensor: MPU6050
- Communication protocol: I²C
- Target sampling frequency: 50 Hz
- Exercise: 10 bicep curls (assumed ground truth; confirm against actual repetitions)
- Recording duration: approximately 20.9 seconds
- Valid samples: 1,046
- Raw data: `real_curls_02.csv`

## Experiment 2: Gyroscope Bias Calibration

Stationary measurements from the initial 1.5 seconds were averaged to estimate sensor offsets.

| Axis | Measured bias (°/s) |
|---|---:|
| X | +0.016976 |
| Y | −4.810971 |
| Z | −2.185105 |

These offsets were subtracted from subsequent gyroscope measurements during processing.

## Experiment 3: Rep Detection Configuration

Six calibrated axis and direction configurations were evaluated using the same experimental recording.

| Axis | Direction | Detected reps | Expected reps | Absolute count error |
|---|---:|---:|---:|---:|
| X | +1 | 10 | 10 | 0% |
| X | −1 | 10 | 10 | 0% |
| Y | +1 | 8 | 10 | 20% |
| Y | −1 | 9 | 10 | 10% |
| Z | +1 | 3 | 10 | 70% |
| Z | −1 | 2 | 10 | 80% |

### Effect of bias correction

| Configuration | Before calibration | After calibration |
|---|---:|---:|
| Y-axis (+1) | 6 | 8 |
| Z-axis (+1) | 2 | 3 |

### Selected configuration

- Detection axis: `gx_dps`
- Direction: +1 (preliminary)
- Gyroscope bias: (0.017, −4.811, −2.185) °/s
- Detected repetitions: 10
- Absolute repetition count error: 0% on the calibration recording

### Conclusion

The X-axis gyroscope exhibited the clearest periodic motion during bicep curls and produced the correct total repetition count in both directions. Bias correction also improved detection counts on the Y and Z axes.

The X-axis was selected for subsequent testing without modifying the original detection algorithm.

### Limitations

- Results are based on a single calibration recording.
- Correct total count does not independently establish correct detection of every individual repetition.
- Independent validation is required to assess generalizability.
- Sensor orientation, exercise type, movement speed, and user differences may affect performance.
- Positive and negative directions require further comparison against actual repetition completion times.

### Supporting evidence

- `real_curls_02.csv`
- `real_curls_02.png`
- `real_reps_x_calibrated.png`
- `real_reps_x_reversed.png`
- `real_reps_y.png`
- `real_reps_z.png`

## Experiment 4: Independent Validation

To be completed using the selected configuration without further parameter tuning.

| Trial | Actual reps | Detected reps | Absolute count error |
|---|---:|---:|---:|
| Independent 10-rep set | 10 | TBD | TBD |
| Longer set | 15 | TBD | TBD |
| Different user | 8 | TBD | TBD |
| Stationary control | 0 | TBD | N/A |
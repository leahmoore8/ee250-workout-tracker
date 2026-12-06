# Submission finish checklist - December 6

Deadline confirmed by Leah: December 7 at 11:59 p.m.; target completion today, December 6.

## Hardware and demo priorities
1. Stable IMU stream for at least 60 seconds, no resets/errors/gaps.
2. Launch live bridge/dashboard; verify a manually counted 10-rep set and rest.
3. Physically confirm OLED mirrors reps/set/rest and shows offline after host stop.
4. Check MAX30102 wiring/address; capture uncovered -> stationary contact -> uncovered.
5. If stable contact signals exist, assess experimental BPM. Otherwise demonstrate
   motion tracking and clearly state PPG limitations; do not invent successful HR.
6. Record final evidence and update README/diagrams to match observed behavior.

## Required deliverables from assignment
- Source code with AI acknowledgment and reproducible setup.
- submission/drafts/README.txt: team names, compile/run instructions, external libraries (prepared).
- submission/drafts/README.pdf: rubric names PDF while deliverables name TXT; provide both.
- Write-up PDF, maximum 2 pages: names, purpose/functionality, graphical block
  diagram, components/protocols/processing/design, limitations/causes/lessons,
  transparent AI acknowledgment. Final results must come from observed tests.
- Publicly accessible narrated video, maximum 4 minutes, showing project in action.
- Teamwork assessment survey (link on Piazza); each partner answers personally.
- In-person demo/interview per course schedule, with both partners ready to explain design.

## Suggested video sequence (under 4 minutes)
0:00-0:25 problem, teammates, wrist hardware and laptop nodes.
0:25-0:55 diagram: I2C, USB, local MQTT, processing and OLED return.
0:55-2:20 real rep/set/rest demonstration; show both dashboard and OLED.
2:20-2:55 PPG result if verified, otherwise honest limitation and raw signal test.
2:55-3:30 filtering/state machine, quality gates and fault handling.
3:30-3:50 validation results, limitations and lessons learned.

No report/video has been found in the repository at the start of today's review.

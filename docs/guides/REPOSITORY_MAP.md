# Repository map

| Folder | Purpose |
|---|---|
| main/ | ESP32 acquisition entry point |
| main/sensors/ | MAX30102 driver |
| main/display/ | OLED driver and host feedback |
| host/ | Stable Python launch commands, runtime processing and capture tools |
| tests/host/ | Host regression tests; run `.venv/bin/python tests/run_tests.py` |
| docs/guides/ | Setup, collaboration and data collection |
| docs/diagrams/ | Current presentation diagram and editable source |
| submission/ | Final-deliverable staging and checklist |
| data/ | Preserved raw recordings, labels and reference data |
| archive/ | Superseded documentation and backups |

Host modules remain together so existing CLI commands and offline imports keep working.
The separate offline-algorithms worktree has not been merged or reorganized.

# Working together

Use separate checkouts and feature branches. Leah owns hardware capture and serial/OLED
integration. Agree on Firuz's files before editing; the separate offline-algorithms
worktree remains unmerged. Raw recordings are local unless explicitly shared.

Fresh checkout:

```bash
git clone https://github.com/leahmoore8/ee250-workout-tracker.git
cd ee250-workout-tracker
git switch -c firuz/demo-prep
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r host/requirements.txt
python -m unittest discover -s host -p 'test_*.py'
```

For an existing checkout, inspect `git status` and commit local work first. Then
fetch and fast-forward main if possible; never reset away uncommitted work or force
push to resolve divergence. Make new work on a feature branch. Push that branch and
review/test its changes before merging to main. Do not change both sides of the
USB protocol independently without coordination.

Hardware firmware requires ESP-IDF 6.0.2 and target esp32s3. New builds use tracked
sdkconfig.defaults for the USB console; an existing sdkconfig takes precedence.
The read-only recorder requires neither MQTT nor a functional OLED return path.
See DATA_COLLECTION.md for five-minute labeled trials.

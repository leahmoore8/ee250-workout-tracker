#!/usr/bin/env python3
"""Run host regression tests from any working directory."""
from pathlib import Path
import sys, unittest
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'host'))
suite=unittest.defaultTestLoader.discover(str(root/'tests'/'host'))
raise SystemExit(not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful())

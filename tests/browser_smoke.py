"""Compatibility entry point for the current browser smoke suite."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).with_name('visual_smoke.py')), run_name='__main__')

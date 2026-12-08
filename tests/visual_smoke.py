"""Current pilot UI smoke entry point; uses a temporary database."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).with_name('pilot_smoke.py')),run_name='__main__')

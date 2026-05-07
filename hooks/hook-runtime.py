# hooks/hook-runtime.py
import sys
import os
from pathlib import Path

# When running as exe, set working directory to exe location
if getattr(sys, 'frozen', False):
    os.chdir(Path(sys.executable).parent)
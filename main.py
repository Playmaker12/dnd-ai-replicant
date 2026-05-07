# main.py

import sys
import os
from pathlib import Path

# Handle PyInstaller frozen environment
if getattr(sys, 'frozen', False):
    # Running as compiled exe
    app_dir = Path(sys.executable).parent
    os.chdir(app_dir)
    sys.path.insert(0, str(app_dir))
else:
    # Running as script
    sys.path.insert(0, str(Path(__file__).parent))

from gui.app import launch

if __name__ == "__main__":
    launch()
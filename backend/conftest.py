import sys
import pathlib

# Ensure `app/` is importable when running pytest from the backend/ directory
sys.path.insert(0, str(pathlib.Path(__file__).parent))

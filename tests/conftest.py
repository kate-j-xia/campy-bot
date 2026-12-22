import importlib.util
import sys
from pathlib import Path

# Tests always use the example config, never a real config.py with secrets.
example = Path(__file__).parent.parent / "config.example.py"
spec = importlib.util.spec_from_file_location("config", example)
config = importlib.util.module_from_spec(spec)
spec.loader.exec_module(config)
sys.modules["config"] = config

"""[BE] Support workspace-local dependencies without changing global Python."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
if (ROOT / '.packages').exists():
    sys.path.insert(0, str(ROOT / '.packages'))

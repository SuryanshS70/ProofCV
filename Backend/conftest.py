import sys
from pathlib import Path

# app.xxx imports (used by API layer)
sys.path.insert(0, str(Path(__file__).parent))
# models / normalizer flat imports (used by existing tests)
sys.path.insert(0, str(Path(__file__).parent / "app"))

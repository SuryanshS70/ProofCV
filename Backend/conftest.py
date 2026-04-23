# conftest.py
# Place this file at: Backend/conftest.py
#
# Adds Backend/app to sys.path so pytest can resolve `models`,
# `normalizer`, and any future app modules — regardless of which
# directory pytest is invoked from.

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "app"))

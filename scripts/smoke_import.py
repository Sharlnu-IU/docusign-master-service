#!/usr/bin/env python
"""Quick sanity check that settings load and app imports."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import get_settings
from app.main import app


def main() -> None:
    settings = get_settings()
    print(f"env={settings.app_env} routes={len(app.routes)}")


if __name__ == "__main__":
    main()
